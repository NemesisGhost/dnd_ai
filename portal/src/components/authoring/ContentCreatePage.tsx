import { useState } from "react"
import type { ReactNode } from "react"
import { Link, useLocation, useNavigate, useParams } from "react-router"
import { useSession } from "../../context/SessionContext"
import { useAuthoringMutation } from "../../hooks/useAuthoringMutation"
import { useAuthoringResource } from "../../hooks/useAuthoringResource"
import { usePageArrival } from "../../hooks/usePageArrival"
import { useWorldCapability, WORLD_CANON_EDIT } from "../../hooks/useWorldCapability"
import { useUnsavedChangesGuard } from "../../hooks/useUnsavedChangesGuard"
import { useOutcomeUnknown } from "../../hooks/outcomeUnknown"
import type { MutationContext } from "../../api/worlds"
import { resolveTask } from "../../navigation/resolveTask"
import { useHasTaskOrigin } from "../../navigation/useTaskLinkState"
import { ERROR_CODE_MESSAGE, fieldForErrorCode } from "../../utils/authoringValidation"
import { TaskBreadcrumb } from "../navigation/TaskBreadcrumb"
import { ConfirmDialog } from "./ConfirmDialog"
import { AuthoringForm, ErrorSummary, FormActions, MutationStatusMessage } from "./feedback"
import type { FieldError } from "./feedback"
import "./authoring.css"

export interface FieldsRenderProps<TOptions, TValues> {
    campaignId: string
    options: TOptions
    values: TValues
    setValues: (values: TValues) => void
    errorFor: (fieldId: string) => string | null
}

// Everything that differs between content types. The shell owns what must not
// differ: loading the server's options (and treating a refused read as "no
// permission"), the typed form, client-side mirrors of the server limits, the
// idempotent single-flight save, server-code -> field mapping, `replace`
// navigation after create, the unsaved-change guard, focus, and announcements.
export interface ContentCreateConfig<TOptions, TValues, TBody, TResult> {
    // Lowercase noun for copy: "location".
    noun: string
    heading: string
    lead: string
    breadcrumbLabel: string
    worldPath: (campaignId: string) => string
    // Optional: the collection the person came from (the entry's task names it), when it differs
    // from `worldPath`. Given the page's own address, so the task is read for this route.
    listPath?: (campaignId: string, state: unknown, pathname: string) => string
    // Optional: the breadcrumb text, when it depends on where the person came from.
    breadcrumbLabelFor?: (campaignId: string, state: unknown, pathname: string) => string
    // Optional: show the shared task breadcrumb (navigation/TaskBreadcrumb) instead of the single
    // back link, and carry the task to the created record, when the arrival names an origin (its own
    // valid task, or an older entry's key that adapts into one). After a direct entry the single back
    // link, with its existing fallback, is kept exactly as before. Cancel and the record's own state
    // are unchanged either way. Only the character-create family uses it so far.
    taskBreadcrumb?: boolean
    optionsPath: (campaignId: string) => string
    canCreate: (options: TOptions) => boolean
    // Records that are campaign-originated (player-character identity, ADR 0020 E3) need no
    // world Editor role; every other definition is shared world canon and does.
    campaignOriginated?: boolean
    initialValues: (options: TOptions) => TValues
    isDirty: (values: TValues, initial: TValues) => boolean
    validate: (values: TValues, options: TOptions) => FieldError[]
    toBody: (values: TValues, options: TOptions) => TBody
    create: (campaignId: string, body: TBody, ctx: MutationContext) => Promise<TResult>
    resultPath: (campaignId: string, result: TResult) => string
    announce: string
    saveLabel: string
    pendingLabel: string
    renderFields: (props: FieldsRenderProps<TOptions, TValues>) => ReactNode
}

interface Props<TOptions, TValues, TBody, TResult> {
    config: ContentCreateConfig<TOptions, TValues, TBody, TResult>
}

export function ContentCreatePage<TOptions, TValues, TBody, TResult>({
    config,
}: Props<TOptions, TValues, TBody, TResult>) {
    const { campaignId = "" } = useParams()
    const { state } = useAuthoringResource<TOptions>(config.optionsPath(campaignId))
    const hasWorldEdit = useWorldCapability(campaignId, WORLD_CANON_EDIT)
    const needsWorldEdit = config.campaignOriginated !== true && !hasWorldEdit
    const headingRef = usePageArrival(state.kind === "ready" || needsWorldEdit)
    const headingId = `create-${config.noun.replace(/\s+/g, "-")}-heading`
    const { pathname: arrivalPath, state: arrival } = useLocation()
    const listPath = config.listPath?.(campaignId, arrival, arrivalPath) ?? config.worldPath(campaignId)
    const hasOrigin = useHasTaskOrigin()
    const denied = (
        <p role="alert">You do not have permission to create {config.noun}s in this campaign.</p>
    )

    return (
        <section className="authoring-page" aria-labelledby={headingId}>
            {config.taskBreadcrumb === true && hasOrigin ? (
                <TaskBreadcrumb />
            ) : (
                <p className="authoring-page__breadcrumb">
                    <Link to={listPath}>
                        {config.breadcrumbLabelFor?.(campaignId, arrival, arrivalPath) ?? config.breadcrumbLabel}
                    </Link>
                </p>
            )}
            <h1 id={headingId} ref={headingRef} tabIndex={-1}>
                {config.heading}
            </h1>
            {needsWorldEdit ? (
                <p role="alert">Editing shared world content requires the world Editor role. Ask the world owner.</p>
            ) : state.kind === "loading" ? (
                <p role="status">Loading…</p>
            ) : state.kind === "denied" || state.kind === "unavailable" ? (
                denied
            ) : state.kind === "error" ? (
                <p role="alert">The form could not be loaded. Try reloading the page.</p>
            ) : !config.canCreate(state.data) ? (
                denied
            ) : (
                <CreateForm
                    key={campaignId}
                    campaignId={campaignId}
                    options={state.data}
                    config={config}
                    listPath={listPath}
                />
            )}
        </section>
    )
}

function CreateForm<TOptions, TValues, TBody, TResult>({
    campaignId,
    options,
    config,
    listPath,
}: {
    campaignId: string
    options: TOptions
    config: ContentCreateConfig<TOptions, TValues, TBody, TResult>
    listPath: string
}) {
    const navigate = useNavigate()
    const { pathname, state: arrivalState } = useLocation()
    const hasOrigin = useHasTaskOrigin()
    const { reload } = useSession()
    const [initial] = useState(() => config.initialValues(options))
    const [values, setValues] = useState<TValues>(initial)
    const [errors, setErrors] = useState<FieldError[]>([])
    const [attempt, setAttempt] = useState(0)
    const guard = useUnsavedChangesGuard(config.isDirty(values, initial))
    const unknownOutcome = useOutcomeUnknown(guard.blocked)

    const mutation = useAuthoringMutation<TBody, TResult>({
        scopeKey: `create-${config.noun}:${campaignId}`,
        request: (body, ctx) => config.create(campaignId, body, ctx),
        onSuccess: (created) => {
            guard.release()
            // Replace, so Back never returns to a form that was already submitted.
            // The created record takes this page's place in the task: same root, trail and list state,
            // without the "New ..." page itself (it is the page being replaced). No legacy key is added.
            const resolved = config.taskBreadcrumb === true && hasOrigin ? resolveTask(pathname, arrivalState) : null
            const task =
                resolved === null
                    ? undefined
                    : {
                          v: resolved.task.v,
                          root: resolved.task.root,
                          scope: resolved.task.scope,
                          trail: resolved.task.trail,
                          ...(resolved.task.list === undefined ? {} : { list: resolved.task.list }),
                      }
            void navigate(config.resultPath(campaignId, created), {
                replace: true,
                state: {
                    ...(task === undefined ? {} : { task }),
                    announce: config.announce,
                },
            })
        },
    })

    const pending = mutation.status.kind === "pending"
    const error = mutation.status.kind === "error" ? mutation.status.error : null
    const serverField = error ? fieldForErrorCode(error.code) : null
    const serverErrors: FieldError[] =
        serverField !== null && error?.code
            ? [{ fieldId: serverField, message: ERROR_CODE_MESSAGE[error.code] ?? "Check this field." }]
            : []
    const all = [...errors, ...serverErrors]
    const errorFor = (fieldId: string) => all.find((e) => e.fieldId === fieldId)?.message ?? null

    function handleSubmit() {
        const found = config.validate(values, options)
        setErrors(found)
        setAttempt((n) => n + 1)
        if (found.length > 0) {
            return
        }
        mutation.submit(config.toBody(values, options))
    }

    return (
        <>
            <p className="authoring-page__lead">{config.lead}</p>
            <AuthoringForm label={config.heading} onSubmit={handleSubmit}>
                <ErrorSummary errors={all} attempt={attempt} />
                {error !== null && serverField === null ? (
                    <MutationStatusMessage error={error} onRetry={mutation.retry} onCheckSession={reload} />
                ) : null}
                {config.renderFields({ campaignId, options, values, setValues, errorFor })}
                <FormActions
                    pending={pending}
                    saveLabel={config.saveLabel}
                    pendingLabel={config.pendingLabel}
                    onCancel={() => void navigate(listPath)}
                />
            </AuthoringForm>
            <ConfirmDialog
                open={guard.blocked}
                title={`Discard this new ${config.noun}?`}
                description={
unknownOutcome ? "You have entered details that may not have been saved." : "You have entered details that have not been saved."}
                confirmLabel="Discard"
                cancelLabel="Keep editing"
                onConfirm={guard.discard}
                onCancel={guard.stay}
            />
        </>
    )
}
