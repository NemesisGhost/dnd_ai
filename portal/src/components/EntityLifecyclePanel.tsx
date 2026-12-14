import { createContext, useContext, useRef, useState } from "react"
import type { ReactNode, RefObject } from "react"
import { useNavigate } from "react-router"
import { entityLifecyclePath, runEntityAction } from "../api/entityLifecycle"
import { useSession } from "../context/SessionContext"
import { useCampaignCapability } from "../hooks/useCampaignCapability"
import { useAuthoringMutation } from "../hooks/useAuthoringMutation"
import type { RefreshOutcome } from "../hooks/useAuthoringMutation"
import { useAuthoringResource } from "../hooks/useAuthoringResource"
import { useConfirmedRefresh, useUnreadWrite } from "../hooks/useConfirmedRefresh"
import { combineRefetchOutcomes } from "../utils/refreshOutcome"
import type {
    EntityLifecycleView,
    EntityTransitionBody,
    EntityTransitionResponse,
    ReplacementCandidate,
    SupersedeBody,
} from "../types/entityLifecycle"
import { validateReason } from "../utils/authoringValidation"
import { describeBlockedReason, STATUS_DERIVED_REASONS } from "../utils/blockedReason"
import { useAnnounce } from "./authoring/announcer"
import { ConfirmDialog } from "./authoring/ConfirmDialog"
import { DetailPanel } from "./DetailPanel"
import { LifecycleBadge, MutationStatusMessage } from "./authoring/feedback"
import { EntitySourcesSection } from "./EntitySourcesSection"
import { SupersedeEntityDialog } from "./SupersedeEntityDialog"
import "./authoring/authoring.css"

// The action travels with the body so a submit never depends on state that has
// not rendered yet (the immediate path sets the action and submits together).
interface Submission {
    action: string
    body: EntityTransitionBody | SupersedeBody
}

interface ActionSpec {
    label: string
    title: string
    description: string
    done: string
    // "none": no reason field; "optional" / "required": shown in the dialog.
    reason: "none" | "optional" | "required"
    // Submitting for review is non-destructive and skips the confirmation.
    immediate?: boolean
}

const ACTIONS: Readonly<Record<string, ActionSpec>> = {
    submit_for_review: {
        label: "Submit for review",
        title: "Submit for review?",
        description: "A reviewer can then approve or reject it.",
        done: "Submitted for review",
        reason: "none",
        immediate: true,
    },
    return_to_draft: {
        label: "Return to draft",
        title: "Return to draft?",
        description: "It leaves review and can be edited again.",
        done: "Returned to draft",
        reason: "optional",
    },
    approve: {
        label: "Approve",
        title: "Approve this record?",
        description: "It is approved but not yet part of canon until published.",
        done: "Approved",
        reason: "none",
    },
    reject: {
        label: "Reject",
        title: "Reject this record?",
        description: "It is kept as rejected and can be returned to draft.",
        done: "Rejected",
        reason: "optional",
    },
    publish: {
        label: "Publish as canon",
        title: "Publish as canon?",
        description: "Players will be able to see it wherever their access allows.",
        done: "Published as canon",
        reason: "none",
    },
    archive: {
        label: "Archive",
        title: "Archive this record?",
        description: "It is hidden from players and lists by default, and kept as history.",
        done: "Archived",
        reason: "optional",
    },
    restore: {
        label: "Restore",
        title: "Restore this record?",
        description: "It becomes active again. Say why it is being restored.",
        done: "Restored",
        reason: "required",
    },
    delete_draft: {
        label: "Delete draft",
        title: "Delete this draft?",
        description: "The draft is permanently removed. This cannot be undone.",
        done: "Draft deleted",
        reason: "required",
    },
}

const ORDER = [
    "submit_for_review",
    "return_to_draft",
    "approve",
    "reject",
    "publish",
    "supersede",
    "archive",
    "restore",
    "delete_draft",
]

const STATUS_LABEL: Readonly<Record<string, string>> = {
    draft: "Draft",
    proposed: "In review",
    approved: "Approved",
    canon: "Canon",
    superseded: "Superseded",
    rejected: "Rejected",
}

function actionLabel(code: string): string {
    return code === "supersede" ? "Supersede" : (ACTIONS[code]?.label ?? code)
}

interface EntityLifecyclePanelProps {
    campaignId: string
    entityId: string
    // The World category, so the sources section can link to the provenance page.
    category?: string
    // Called after a successful transition so the page above can refetch.
    onChanged?: () => void
}

// Server-driven lifecycle controls for one world record. It renders only for a
// campaign member whose bootstrap lists `canon.edit`, and only the actions the
// server's `available_actions` reports; blocked actions are explained, not
// disabled in place. Players (no capability) trigger no request at all.
export function EntityLifecyclePanel({ campaignId, entityId, category, onChanged }: EntityLifecyclePanelProps) {
    // Players (and any render without a session) mount nothing and send no
    // request; the loading hooks live in the inner component.
    if (!useCampaignCapability(campaignId, "canon.edit")) {
        return null
    }
    return <LoadedPanel campaignId={campaignId} entityId={entityId} category={category} onChanged={onChanged} />
}

function LoadedPanel({ campaignId, entityId, category, onChanged }: EntityLifecyclePanelProps) {
    const { state, refetch } = useAuthoringResource<EntityLifecycleView>(
        entityLifecyclePath(campaignId, entityId),
    )
    if (state.kind !== "ready" || !state.data.lifecycle_managed) {
        return null
    }
    return (
        <>
            <LifecycleControls
                key={state.data.row_version}
                campaignId={campaignId}
                view={state.data}
                refetch={refetch}
                onChanged={onChanged}
            />
            <EntitySourcesSection campaignId={campaignId} entityId={entityId} category={category} />
        </>
    )
}

interface PanelProps {
    campaignId: string
    view: EntityLifecycleView
    refetch: () => Promise<RefreshOutcome>
    // Called after a transition, once the record is read again. A caller that reads more than the
    // record (a claim's detail) may return what those reads did: anything but "ok" means the
    // change is confirmed but the page is behind, so the transition is not announced as done.
    onChanged?: () => void | Promise<RefreshOutcome>
    // The page reports a step that was confirmed but not read back itself (its own notice and its own
    // way to read again), so the panel adds neither a second notice nor a hold of its own, and announces
    // neither "saved, but" nor the step as done when it also passes `onStepConfirmed`: the page does, once,
    // when it knows how the reads ended.
    pageReportsRefresh?: boolean
    // Called once a step is confirmed, just before the record is read again, with what the step is
    // announced as. For a page that reports the read-back itself (`pageReportsRefresh`) and must announce
    // the step as done when its own reads recover. Absent: nothing changes for other pages.
    onStepConfirmed?: (done: string) => void
    // Set while the page holds unsaved edits to the record: every action then asks first, and says
    // the edits are not part of the change.
    unsavedEdits?: boolean
    // Where a deleted draft goes next (default: the World list).
    afterDeletePath?: string
}

// The forward steps of the state machine, in the order they are offered as "the next step".
const FORWARD = ["submit_for_review", "approve", "publish"]

interface LifecycleActions {
    view: EntityLifecycleView
    available: Set<string>
    pending: boolean
    open: (code: string) => void
    errorNode: ReactNode
    // Submitting for review has no dialog, so its failure is shown inline.
    inlineError: boolean
    // "Saved, but the latest data could not be loaded", while a step that was confirmed has not been read
    // back. Rendered beside the actions, because the dialog that sent the step closes once it is saved.
    savedNotice: ReactNode
    // The step is confirmed and what is shown is still from before it: no further step is offered.
    held: boolean
    moreRef: RefObject<HTMLDetailsElement | null>
}

const ActionsContext = createContext<LifecycleActions | null>(null)

// The state and dialogs of the lifecycle actions for one record. Mounted once, by
// `LifecycleActionsProvider`, so every place that offers an action (a primary button in a review
// section, the full set in a publication section) drives the same mutation and the same dialog.
function useLifecycleActions({
    campaignId,
    view,
    refetch,
    onChanged,
    unsavedEdits = false,
    afterDeletePath,
    pageReportsRefresh = false,
    onStepConfirmed,
}: PanelProps): { actions: LifecycleActions; dialogs: ReactNode } {
    const navigate = useNavigate()
    const announce = useAnnounce()
    const { reload } = useSession()
    const [action, setAction] = useState<string | null>(null)
    const [reason, setReason] = useState("")
    const [reasonError, setReasonError] = useState<string | null>(null)
    const [version, setVersion] = useState(view.row_version)
    // A new version of the record (an action took effect, or it was reloaded) closes any dialog.
    if (version !== view.row_version) {
        setVersion(view.row_version)
        setAction(null)
        setReason("")
        setReasonError(null)
    }
    // The server already offers only the actions this caller holds on the world and the campaign
    // (`authorized_record_actions`), so the panel renders what it is given and decides nothing.
    const available = new Set(view.available_actions)
    const spec = action === null ? undefined : ACTIONS[action]
    const moreRef = useRef<HTMLDetailsElement>(null)
    const asksFirst = (code: string | null) => code !== null && (ACTIONS[code]?.immediate !== true || unsavedEdits)

    // Everything the step changed, read back: the record's lifecycle and whatever the page reads with
    // it. "ok" only when every read was applied.
    const readBack = async (): Promise<RefreshOutcome> =>
        combineRefetchOutcomes([await refetch(), (await onChanged?.()) ?? "ok"])
    // A confirmed step that was not read back. It is kept here, not in the mutation's status: the
    // status belongs to the record's version and ends with it, while the step is still unread.
    const unread = useUnreadWrite<string>()
    const mutation = useAuthoringMutation<Submission, EntityTransitionResponse>({
        scopeKey: `entity:${view.entity_id}:${view.row_version}`,
        request: (submission, ctx) =>
            runEntityAction(campaignId, view.entity_id, submission.action, submission.body, ctx),
        ownsRefreshNotice: true,
        onSuccess: async (result) => {
            const message = action === "supersede" ? "Record superseded" : (spec?.done ?? "Updated")
            setAction(null)
            setReason("")
            if (result.deleted === true) {
                void navigate(afterDeletePath ?? `/app/${encodeURIComponent(campaignId)}/world`, {
                    state: { announce: message },
                })
                return
            }
            onStepConfirmed?.(message)
            const outcome = await readBack()
            // A page that reports the read-back itself classifies it (a refusal is an answer, a superseded read
            // waits for the newer one, only a failed read is "saved, but") and announces the step: it was
            // handed what the step is announced as through `onStepConfirmed`.
            if (pageReportsRefresh && onStepConfirmed !== undefined) return outcome
            if (outcome === "ok") {
                announce(message)
            } else {
                // Saved, but the record on screen is the one from before. Said at once (this
                // component may be replaced when the record is read again), then held and offered a
                // read; "done" is announced only when that read works.
                announce("Saved, but the latest data could not be loaded.")
                if (!pageReportsRefresh) unread.mark(message)
            }
            return outcome
        },
    })
    const refreshed = useConfirmedRefresh({
        status: unread.status,
        reset: unread.end,
        what: "status of this record",
        message: unread.value,
        read: readBack,
        // The page stands in an empty lifecycle while its own read has not worked; the read that then
        // works is what recovers a step that was saved before it.
        pageStale: !view.lifecycle_managed,
    })

    function open(next: string) {
        if (refreshed.held) return
        mutation.reset()
        setReason("")
        setReasonError(null)
        setAction(next)
        // A button in the More menu is hidden once the menu closes, so it cannot take focus back
        // when the dialog closes. Focus goes to the menu's own control first: it is what the dialog
        // records as its opener.
        const menu = moreRef.current
        if (menu?.contains(document.activeElement)) menu.querySelector("summary")?.focus()
        menu?.removeAttribute("open")
        if (ACTIONS[next]?.immediate === true && !unsavedEdits) {
            mutation.submit({ action: next, body: { expected_row_version: view.row_version } })
        }
    }

    function confirm() {
        if (spec === undefined || refreshed.held) return
        const problem = validateReason(reason, spec.reason === "required")
        setReasonError(problem)
        if (problem) return
        mutation.submit({
            action: action ?? "",
            body: {
                expected_row_version: view.row_version,
                ...(spec.reason === "none" ? {} : { reason: reason.trim() === "" ? null : reason.trim() }),
            },
        })
    }

    function confirmSupersede(replacement: ReplacementCandidate) {
        if (refreshed.held) return
        mutation.submit({
            action: "supersede",
            body: {
                expected_row_version: view.row_version,
                replacement_entity_id: replacement.entity_id,
                replacement_expected_row_version: replacement.row_version,
            },
        })
    }

    const error = mutation.status.kind === "error" ? mutation.status.error : null
    const errorNode =
        error === null ? null : error.kind === "stale" ? (
            <div role="alert" className="authoring-message authoring-message--warning">
                <div>
                    <p>Someone else changed this record. Reload it to see the latest version.</p>
                    <button
                        type="button"
                        className="authoring-button"
                        onClick={() => {
                            mutation.reset()
                            setAction(null)
                            void refetch().then(() => void onChanged?.())
                        }}
                    >
                        Load latest version
                    </button>
                </div>
            </div>
        ) : (
            <MutationStatusMessage error={error} onRetry={mutation.retry} onCheckSession={reload} />
        )
    const pending = mutation.status.kind === "pending"
    const dialogAction = action !== null && action !== "supersede" && spec !== undefined && asksFirst(action)

    const dialogs = (
        <>
            {/* Stays mounted and toggles `open`: the dialog hands focus back only when it closes. */}
            <ConfirmDialog
                open={dialogAction}
                title={spec?.title ?? ""}
                description={
                    unsavedEdits
                        ? `${spec?.description ?? ""} Your unsaved edits are not part of this change; they stay in the form.`
                        : (spec?.description ?? "")
                }
                confirmLabel={spec?.label ?? ""}
                onConfirm={confirm}
                onCancel={() => setAction(null)}
                pending={pending}
                reason={
                    spec === undefined || spec.reason === "none"
                        ? undefined
                        : {
                              label: spec.reason === "required" ? "Reason" : "Reason (optional)",
                              required: spec.reason === "required",
                              value: reason,
                              onChange: setReason,
                              error: reasonError,
                          }
                }
                error={dialogAction ? errorNode : null}
            />
            <SupersedeEntityDialog
                open={action === "supersede"}
                campaignId={campaignId}
                entityId={view.entity_id}
                entityName={view.canonical_name}
                onConfirm={confirmSupersede}
                onCancel={() => setAction(null)}
                pending={pending}
                error={errorNode}
            />
        </>
    )
    return {
        actions: {
            view,
            available,
            pending,
            open,
            errorNode,
            inlineError: spec?.immediate === true && !unsavedEdits,
            savedNotice: refreshed.notice,
            held: refreshed.held,
            moreRef,
        },
        dialogs,
    }
}

// Shares one set of lifecycle actions (and their confirmation dialogs) with every control below
// it, so a page can offer an action in more than one section without a second mutation.
export function LifecycleActionsProvider({ children, ...props }: PanelProps & { children: ReactNode }) {
    const { actions, dialogs } = useLifecycleActions(props)
    return (
        <ActionsContext.Provider value={actions}>
            {/* A page stands in an unmanaged lifecycle while its own read of it has not worked. No control
                below is rendered then, so what was saved is said here. */}
            {props.view.lifecycle_managed ? null : actions.savedNotice}
            {children}
            {dialogs}
        </ActionsContext.Provider>
    )
}

function useActions(): LifecycleActions {
    const actions = useContext(ActionsContext)
    if (actions === null) throw new Error("Lifecycle controls need a LifecycleActionsProvider.")
    return actions
}

const actionButtonLabel = (code: string): string => (code === "supersede" ? "Supersede…" : actionLabel(code))

// The next forward step (submit for review, approve or publish), as the primary button of a
// review section, so the step is there without a second click. Renders nothing when none is
// available to the person.
export function LifecycleReviewAction() {
    const { available, pending, open, errorNode, inlineError, savedNotice, held } = useActions()
    const code = FORWARD.find((c) => available.has(c))
    if (code === undefined) return null
    return (
        <div className="lifecycle-compact" role="group" aria-label="Review decision">
            {savedNotice}
            <button
                type="button"
                className="authoring-button authoring-button--primary"
                disabled={pending || held}
                onClick={() => open(code)}
            >
                {actionLabel(code)}
            </button>
            {inlineError ? <div className="lifecycle-compact__error">{errorNode}</div> : null}
        </div>
    )
}

// Every action the server offers: the next step as the primary button, the rest under "More".
export function LifecycleActionList() {
    const { view, available, pending, open, errorNode, inlineError, moreRef, savedNotice, held } = useActions()
    const visible = ORDER.filter((code) => available.has(code))
    // The next forward step. When there is none, the step that leads out of a dead end is the
    // primary one instead of hiding under "More": Restore for an archived record, and Return to
    // draft for a rejected one.
    const primary =
        FORWARD.find((code) => available.has(code)) ??
        (available.has("restore")
            ? "restore"
            : view.canon_status === "rejected" && available.has("return_to_draft")
              ? "return_to_draft"
              : undefined)
    const more = visible.filter((code) => code !== primary)
    const button = (code: string, primaryStyle: boolean) => (
        <button
            key={code}
            type="button"
            className={primaryStyle ? "authoring-button authoring-button--primary" : "authoring-button"}
            disabled={pending || held}
            onClick={() => open(code)}
        >
            {actionButtonLabel(code)}
        </button>
    )
    return (
        <div className="lifecycle-compact" role="group" aria-label="Lifecycle">
            {savedNotice}
            {primary !== undefined ? button(primary, true) : null}
            {more.length > 0 ? (
                <details className="lifecycle-compact__more" ref={moreRef}>
                    <summary className="authoring-button">More</summary>
                    <div className="lifecycle-compact__menu">{more.map((code) => button(code, false))}</div>
                </details>
            ) : null}
            {visible.length === 0 ? (
                <span className="authoring-note">No lifecycle action is available to you right now.</span>
            ) : null}
            {inlineError ? <div className="lifecycle-compact__error">{errorNode}</div> : null}
        </div>
    )
}

// Why actions are unavailable, from the server's `blocked_actions`. A reason a person can act on
// (a parent that is not published yet, a review in progress, anything not recognised) is shown
// next to the actions. The reasons that only restate the status are listed under a collapsed
// disclosure. A host that already explains the blockers itself passes `inlineBlockers={false}`
// and gets every reason in the disclosure; nothing the server sent is ever dropped.
export function LifecycleBlockedReasons({ inlineBlockers = true }: { inlineBlockers?: boolean }) {
    const { view } = useActions()
    const blocked = view.blocked_actions.filter((b) => b.action !== "all")
    const actionable = inlineBlockers ? blocked.filter((b) => !STATUS_DERIVED_REASONS.has(b.reason)) : []
    const collapsed = blocked.filter((b) => !actionable.includes(b))
    const line = (b: (typeof blocked)[number]) => (
        <li key={b.action}>
            {actionLabel(b.action)} unavailable: {describeBlockedReason(b.reason)}
        </li>
    )
    return (
        <>
            {actionable.length > 0 ? (
                <ul className="authoring-note lifecycle-blocked" aria-label="Actions that need something first">
                    {actionable.map(line)}
                </ul>
            ) : null}
            {collapsed.length > 0 ? (
                <details className="disclosure disclosure--plain">
                    <summary>
                        <span>Why other actions are unavailable ({collapsed.length})</span>
                        <span className="disclosure__indicator" aria-hidden="true" />
                    </summary>
                    <ul className="authoring-note" aria-label="Unavailable lifecycle actions">
                        {collapsed.map(line)}
                    </ul>
                </details>
            ) : null}
        </>
    )
}

export function LifecycleControls(props: PanelProps) {
    const { view } = props
    return (
        <LifecycleActionsProvider {...props}>
            <DetailPanel title="Lifecycle" headingId="entity-lifecycle-heading">
                <p>
                    <LifecycleBadge status={view.canon_status} />{" "}
                    {view.lifecycle_status === "archived" ? <LifecycleBadge status="archived" /> : null}
                    <span className="authoring-field__hint"> {STATUS_LABEL[view.canon_status] ?? view.canon_status}</span>
                </p>
                {view.superseded_by !== null ? <p>Replaced by {view.superseded_by.canonical_name}.</p> : null}
                <LifecycleActionList />
                <LifecycleBlockedReasons />
            </DetailPanel>
        </LifecycleActionsProvider>
    )
}
