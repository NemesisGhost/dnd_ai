import { useEffect, useRef } from "react"
import type { FormEvent, ReactNode } from "react"
import {
    AlertTriangle,
    Archive,
    BadgeCheck,
    CheckCircle2,
    Eye,
    FileText,
    Replace,
    XCircle,
} from "lucide-react"
import type { AuthoringError } from "../../types/apiError"
import { ERROR_CODE_MESSAGE } from "../../utils/authoringValidation"
import { useRetryFocus } from "../../hooks/useRetryFocus"
import "./authoring.css"

export interface FieldError {
    fieldId: string
    message: string
}

interface ErrorSummaryProps {
    errors: readonly FieldError[]
    formError?: string | null
    // Incremented by the page on every failed submit attempt; the summary takes
    // focus each time it changes while it has something to say.
    attempt: number
    // A page whose fields can be out of sight (another step, a collapsed row) reveals the field
    // itself; without it a link just focuses the field.
    onFollow?: (fieldId: string) => void
}

// Shown after a failed submit. It is focusable and takes focus on each failed
// attempt, announces once (role="alert"), and links every field error to its
// input. Entered values are never cleared by a failure.
export function ErrorSummary({ errors, formError, attempt, onFollow }: ErrorSummaryProps) {
    const ref = useRef<HTMLDivElement>(null)
    const hasContent = errors.length > 0 || Boolean(formError)

    useEffect(() => {
        if (attempt > 0 && hasContent) {
            ref.current?.focus()
        }
    }, [attempt, hasContent])

    if (!hasContent) {
        return null
    }

    return (
        <div ref={ref} className="authoring-error-summary" role="alert" tabIndex={-1}>
            <h2 className="authoring-error-summary__title">There is a problem</h2>
            {formError ? <p>{formError}</p> : null}
            {errors.length > 0 ? (
                <ul>
                    {errors.map((error) => (
                        <li key={error.fieldId}>
                            <a
                                href={`#${error.fieldId}`}
                                onClick={(event) => {
                                    event.preventDefault()
                                    if (onFollow !== undefined) {
                                        onFollow(error.fieldId)
                                    } else {
                                        document.getElementById(error.fieldId)?.focus()
                                    }
                                }}
                            >
                                {error.message}
                            </a>
                        </li>
                    ))}
                </ul>
            ) : null}
        </div>
    )
}

interface FormActionsProps {
    pending: boolean
    onCancel: () => void
    saveLabel?: string
    pendingLabel?: string
    cancelLabel?: string
    // Navigation shown before Save in the same row (a creation step's Back link).
    leading?: ReactNode
    // Saves by click instead of by submitting a <form>: for actions that sit inside another form,
    // where a nested <form> would submit the outer one in a real browser.
    onSave?: () => void
    // Save is unavailable for a reason shown beside the form (not because a save is pending): for
    // example the record must be re-read before another version-checked save can be sent.
    saveDisabled?: boolean
}

// Explicit Save and Cancel. Save is the only submit button; while pending it is
// disabled, `aria-busy`, and relabelled "Saving…". Cancel never submits.
export function FormActions({
    pending,
    onCancel,
    saveLabel = "Save",
    pendingLabel = "Saving…",
    cancelLabel = "Cancel",
    leading,
    onSave,
    saveDisabled = false,
}: FormActionsProps) {
    return (
        <div className="authoring-actions">
            {leading}
            <button
                type={onSave === undefined ? "submit" : "button"}
                className="authoring-button authoring-button--primary"
                disabled={pending || saveDisabled}
                aria-busy={pending}
                onClick={onSave}
            >
                {pending ? pendingLabel : saveLabel}
            </button>
            <button
                type="button"
                className="authoring-button"
                onClick={onCancel}
                disabled={pending}
            >
                {cancelLabel}
            </button>
        </div>
    )
}

interface AuthoringFormProps {
    onSubmit: () => void
    children: ReactNode
    label: string
}

// A <form noValidate> whose submission is handled by the page (client-side
// mirrors run first). `label` names the form for assistive technology.
export function AuthoringForm({ onSubmit, children, label }: AuthoringFormProps) {
    return (
        <form
            className="authoring-form"
            noValidate
            aria-label={label}
            onSubmit={(event: FormEvent<HTMLFormElement>) => {
                event.preventDefault()
                onSubmit()
            }}
        >
            {children}
        </form>
    )
}

interface MutationStatusMessageProps {
    error: AuthoringError
    onRetry: () => void
    onCheckSession: () => void
}

// Safe, per-kind copy for a failed write. The server's stable `code` selects a
// specific sentence when one exists; nothing from the response body is ever
// rendered. `stale` is deliberately not handled here — see StaleWriteNotice.
export function MutationStatusMessage({
    error,
    onRetry,
    onCheckSession,
}: MutationStatusMessageProps) {
    const specific = error.code !== null ? ERROR_CODE_MESSAGE[error.code] : undefined
    let message: string
    let action: ReactNode = null

    switch (error.kind) {
        case "denied":
            message =
                specific ?? "You do not have permission to do this. Your access may have changed."
            action = (
                <button type="button" className="authoring-button" onClick={onCheckSession}>
                    Check my session
                </button>
            )
            break
        case "unavailable":
            message = "This record no longer exists, or you can no longer access it."
            break
        case "network":
            message =
                "We could not reach the server, so we cannot tell whether this was saved. Your input has been kept. Retrying sends the same request, which will not be applied twice."
            action = (
                <button type="button" className="authoring-button" onClick={onRetry}>
                    Retry
                </button>
            )
            break
        case "server":
            message =
                "Something went wrong on our side, and we cannot tell whether this was saved. Your input has been kept. Retrying sends the same request, which will not be applied twice."
            action = (
                <button type="button" className="authoring-button" onClick={onRetry}>
                    Retry
                </button>
            )
            break
        case "conflict":
            message =
                specific ??
                "That change conflicts with the record's current state. Reload and try again."
            break
        case "invalid":
            message = specific ?? "Check the details you entered and try again."
            break
        default:
            message = "That could not be completed."
    }

    return (
        <div className="authoring-message authoring-message--error" role="alert">
            <AlertTriangle aria-hidden="true" className="authoring-message__icon" />
            <div>
                <p>{message}</p>
                {error.correlationId !== null && error.kind === "server" ? (
                    <p className="authoring-field__hint">Reference: {error.correlationId}</p>
                ) : null}
                {action}
            </div>
        </div>
    )
}

interface SavedRefreshFailedNoticeProps {
    // What could not be re-read, in the page's own words ("campaign settings").
    what: string
    // What was saved ("Saved." unless the write has a name of its own, like "Campaign archived.").
    done?: string
    // Reads again. It never repeats the save.
    // Omitted when another notice on the page already offers the read and is announced.
    onRetry?: () => void
    retrying?: boolean
    // Text only, not a live region: another notice is already announcing the failed read.
    quiet?: boolean
    // Which parts of the page are behind, when the page can tell (one read out of several failed).
    behind?: string
    // Where focus goes when the person used the button and the read then worked (the button is removed with the
    // notice): the page's heading. Absent: the notice does not manage focus.
    retryFocus?: () => HTMLElement | null
}

// Shown when the server confirmed a write but re-reading afterwards failed. The change is saved;
// only the display is behind, so the one action is a read. It is a status (announced politely
// once), not an alert, because nothing the person did has failed.
export function SavedRefreshFailedNotice({
    what,
    done = "Saved.",
    onRetry,
    retrying = false,
    quiet = false,
    behind,
    retryFocus,
}: SavedRefreshFailedNoticeProps) {
    const focus = useRetryFocus<HTMLButtonElement>(retryFocus === undefined ? undefined : () => retryFocus())
    return (
        <div className="authoring-message authoring-message--warning" role={quiet ? undefined : "status"}>
            <AlertTriangle aria-hidden="true" className="authoring-message__icon" />
            <div>
                <p>
                    {done} The latest {what} could not be loaded, so what is shown may be out of date.
                </p>
                {behind !== undefined ? <p>{behind}</p> : null}
                {onRetry !== undefined ? (
                    <button
                        type="button"
                        className="authoring-button"
                        ref={retryFocus === undefined ? undefined : focus.ref}
                        onClick={() => {
                            if (retrying) return
                            if (retryFocus !== undefined) focus.used()
                            onRetry()
                        }}
                        onBlur={retryFocus === undefined ? undefined : focus.left}
                        // aria-disabled, not disabled: a disabled button that has focus drops it to the page.
                        aria-disabled={retrying ? true : undefined}
                        aria-busy={retrying}
                    >
                        {retrying ? "Loading…" : "Load latest"}
                    </button>
                ) : null}
            </div>
        </div>
    )
}

// A visible, persistent "this was saved" result. Deliberately not a live region: the page announces
// the save once through the shared announcer, and a second announcement from here would double it.
export function SavedNotice({ children }: { children: ReactNode }) {
    return (
        <div className="authoring-message authoring-message--success">
            <CheckCircle2 aria-hidden="true" className="authoring-message__icon" />
            <div>{children}</div>
        </div>
    )
}

interface StaleWriteNoticeProps {
    onLoadLatest: () => void
    loading?: boolean
    // The user's unsaved values, shown read-only so nothing typed is lost when
    // the form is replaced by the server's latest version.
    yourChanges?: ReactNode
}

// Shown when another person changed the record first (409 `stale_write`). The
// old row version is never resubmitted: "Load latest version" refetches and
// replaces the form with the server's values, while the user's previous
// unsaved values stay visible below so they can re-apply them.
export function StaleWriteNotice({
    onLoadLatest,
    loading = false,
    yourChanges,
}: StaleWriteNoticeProps) {
    return (
        <div className="authoring-message authoring-message--warning" role="alert">
            <AlertTriangle aria-hidden="true" className="authoring-message__icon" />
            <div>
                <p>
                    Someone else changed this record while you were editing. Load the latest
                    version, then re-apply your changes.
                </p>
                <button
                    type="button"
                    className="authoring-button authoring-button--primary"
                    onClick={onLoadLatest}
                    disabled={loading}
                    aria-busy={loading}
                >
                    {loading ? "Loading…" : "Load latest version"}
                </button>
                {yourChanges ? (
                    <section aria-label="Your unsaved changes" className="authoring-your-changes">
                        <h2>Your unsaved changes</h2>
                        {yourChanges}
                    </section>
                ) : null}
            </div>
        </div>
    )
}

const BADGES: Readonly<
    Record<string, { label: string; Icon: typeof FileText }>
> = {
    draft: { label: "Draft", Icon: FileText },
    proposed: { label: "In review", Icon: Eye },
    approved: { label: "Approved", Icon: CheckCircle2 },
    canon: { label: "Canon", Icon: BadgeCheck },
    superseded: { label: "Superseded", Icon: Replace },
    rejected: { label: "Rejected", Icon: XCircle },
    archived: { label: "Archived", Icon: Archive },
}

interface LifecycleBadgeProps {
    // A canon status code (draft, proposed, …) or `archived`.
    status: string
}

// State is communicated by text AND an icon, never color alone
// (docs/reference/portal-style.md accessibility rules).
export function LifecycleBadge({ status }: LifecycleBadgeProps) {
    const badge = BADGES[status]
    if (badge === undefined) {
        return <span className="authoring-badge">{status}</span>
    }
    const { label, Icon } = badge
    return (
        <span className={`authoring-badge authoring-badge--${status}`}>
            <Icon aria-hidden="true" className="authoring-badge__icon" />
            {label}
        </span>
    )
}
