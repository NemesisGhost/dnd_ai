import { useCallback, useEffect, useRef, useState } from "react"
import { useAnnounce } from "../components/authoring/announcer"
import { useSession } from "../context/SessionContext"
import { classifyApiError } from "../types/apiError"
import type { AuthoringError } from "../types/apiError"
import { useReportOutcomeUnknown } from "./outcomeUnknown"

export type AuthoringMutationStatus =
    | { kind: "idle" }
    | { kind: "pending" }
    // The server confirmed the write and the follow-up refresh worked.
    | { kind: "success" }
    // The server confirmed the write, but re-reading what it changed failed. Nothing failed to
    // save: the caller shows what is stale and offers a read-only retry, never the write again.
    | { kind: "confirmed"; refresh: "failed" }
    // The request did not succeed. A `network` or `server` error may not mean the write did not
    // happen: `retry` repeats the same request under the same key, which is safe either way.
    | { kind: "error"; error: AuthoringError }

export interface MutationRequestContext {
    csrfToken: string
    idempotencyKey: string
    signal: AbortSignal
}

// What a follow-up read did. "failed" is the only value that matters to the mutation: the write is
// still confirmed, but its refresh is reported as failed. Matches `RefetchOutcome`.
export type RefreshOutcome = "ok" | "failed" | "superseded"

export interface UseAuthoringMutationOptions<TBody, TResult> {
    // Identifies what this mutation targets (a record id, a route). Changing
    // it aborts any in-flight request, discards its late response, and resets
    // the status, so a result can never be shown under the wrong record.
    scopeKey: string
    request: (body: TBody, context: MutationRequestContext) => Promise<TResult>
    // Runs once the server has confirmed the write, before the status becomes "success". Callers
    // refetch authoritatively and navigate here. Return the refetch outcome (or throw) to report
    // that the follow-up failed: the write is still confirmed and is never repeated for it.
    // `body` is the body of the attempt that was confirmed, which can be an earlier one than the
    // current draft (see `submit`): clear a draft only if it still equals `body`.
    onSuccess?: (result: TResult, body: TBody) => void | RefreshOutcome | Promise<void | RefreshOutcome>
    // True when the caller renders its own notice for a `confirmed` status. Otherwise the hook
    // announces it, so a confirmed write whose follow-up failed is never silent.
    ownsRefreshNotice?: boolean
    // For a write that creates a durable record the person cannot tell apart from a duplicate (a
    // session log entry, a journey): while an earlier attempt is unresolved, a different body is
    // not sent as a second write. The earlier one is re-sent first (see `submit`). Otherwise an
    // edited body is simply a new request with a new key.
    holdUnresolved?: boolean
    // Runs instead of `onSuccess` when the confirmed attempt is no longer the one that owns this hook's state (it was
    // reset and replaced while in flight). Read-only reconciliation only (a re-read): it must not touch the current
    // form, announce, or move focus, because those belong to the current attempt. Optional; absent means nothing runs.
    onSupersededSuccess?: (result: TResult, body: TBody) => void
}

// What `submit` did with the request: sent it; re-sent an earlier unresolved attempt instead (the
// caller keeps its edited draft and tells the person); or ignored it (one is already pending).
export type SubmitResult = "sent" | "resolving-earlier" | "ignored"

export interface UseAuthoringMutationResult<TBody, TResult> {
    status: AuthoringMutationStatus
    // The server's receipt for the last confirmed write in this scope (its new row version, for
    // one), until the scope changes or `reset` is called.
    receipt: TResult | null
    // An unchanged body re-sends the unresolved attempt exactly (same body, request and key). With
    // `holdUnresolved`, a different body first re-sends that attempt and returns
    // "resolving-earlier", so it never becomes a second write beside one that may have happened.
    submit: (body: TBody) => SubmitResult
    // Repeats the unresolved request exactly (same body, same request, same key). Does nothing
    // once a write is confirmed, so it can never repeat a confirmed write.
    retry: () => void
    // Returns to idle. With `expected` (the status an earlier episode ended in), it does so only while that
    // same status is still the current one, so ending an old episode can never clear a write that has
    // started or finished since.
    reset: (expected?: AuthoringMutationStatus) => void
    // Forgets this scope's unresolved attempt and its reserved key, and returns to idle unless a request is in
    // flight (that one is left to finish and marked withdrawn: if its answer is then lost it is reported through
    // `withdrawn`, not kept as retryable) or the attempt had already failed with a lost answer (that error stays,
    // as withdrawn, so its unknown outcome is not erased). For a caller whose
    // right to send that body has gone: the same body sent later is a new attempt under a new key. It says
    // nothing about the discarded attempt's outcome, which the server may or may not have applied. Other
    // scopes are untouched.
    discard: () => void
    // True while `status` is the error of an attempt that was withdrawn by `discard()` (in flight, or already failed
    // with a lost answer) and whose answer was lost (a network or server failure). Its outcome is unknown: it may have been applied.
    // It is never retryable (nothing of it is kept), so the caller shows its own notice and offers a read, not a
    // retry. Cleared by `reset`, by the next send, and by a scope change.
    withdrawn: boolean
    // True while what happened to a sent write is not known: not yet answered, or its answer was lost. It is
    // false once the server has confirmed it, even while `status` stays "pending" through the follow-up read.
    outcomeUnknown: boolean
}

interface Snapshot<TResult> {
    scopeKey: string
    status: AuthoringMutationStatus
    receipt: TResult | null
    // The error of a withdrawn attempt whose answer was lost (see `UseAuthoringMutationResult.withdrawn`).
    withdrawn?: true
    // The pending write has been confirmed and its follow-up is still running.
    confirmed?: true
}

interface Reservation {
    scopeKey: string
    fingerprint: string
    key: string
}

interface LastAttempt<TBody, TResult> {
    body: TBody
    scopeKey: string
    // The request as it was when the user submitted, so a retry sends the same payload even if
    // the component has since seen a newer row version.
    request: UseAuthoringMutationOptions<TBody, TResult>["request"]
}

const IDLE: AuthoringMutationStatus = { kind: "idle" }

// The one mutation hook for every Phase 14 write. It:
//   - reuses the Idempotency-Key while the serialized body and scope are
//     unchanged (so Retry after a lost response replays instead of duplicating)
//     and rotates it when either changes (edited input is a new request);
//   - retries with the request exactly as first submitted;
//   - ignores a second submit while pending;
//   - aborts on unmount or scope change and ignores late responses;
//   - on a 401 reloads the session instead of showing an error;
//   - never optimistically assumes success, and keeps three outcomes apart: the write was not
//     confirmed ("error"), it was confirmed and the refresh worked ("success"), or it was
//     confirmed and the refresh failed ("confirmed").
export function useAuthoringMutation<TBody, TResult>({
    scopeKey,
    request,
    onSuccess,
    ownsRefreshNotice = false,
    holdUnresolved = false,
    onSupersededSuccess,
}: UseAuthoringMutationOptions<TBody, TResult>): UseAuthoringMutationResult<TBody, TResult> {
    const { state: sessionState, reload } = useSession()
    const announce = useAnnounce()
    const [snapshot, setSnapshot] = useState<Snapshot<TResult>>({ scopeKey, status: IDLE, receipt: null })
    const controllerRef = useRef<AbortController | null>(null)
    const reservationRef = useRef<Reservation | null>(null)
    // The attempt whose outcome is unknown (a network or server failure). Held until it is
    // confirmed or definitively refused, whatever the caller does with its drafts meanwhile.
    const unresolvedRef = useRef<LastAttempt<TBody, TResult> | null>(null)
    // Each send is an attempt with its own number. `inFlightRef` names the one now in flight (and its scope);
    // `discardedRef` names one the caller has withdrawn while it was in flight: when that attempt later fails
    // with an unknown outcome it is not kept as retryable, whatever has changed since. A number belongs to one
    // attempt only, and `ownerRef` (below) names the one that owns the visible state: a settlement of any other
    // attempt does not write status, receipt or the unresolved attempt (a confirmed one still spends its own key and
    // runs its onSuccess). Another scope is a different hook instance with its own refs.
    const attemptSeqRef = useRef(0)
    const inFlightRef = useRef<{ attempt: number; scopeKey: string } | null>(null)
    const discardedRef = useRef<number | null>(null)
    // The attempt that owns the visible state. Every settlement writes state, refs and status only while it is
    // still this attempt (a `reset` followed by a replacement send makes the replacement the owner), so a late
    // answer for an older attempt cannot change what the newer one shows or holds.
    const ownerRef = useRef<number | null>(null)

    // The latest callbacks, read only inside event handlers/promises.
    const requestRef = useRef(request)
    const onSuccessRef = useRef(onSuccess)
    const onSupersededRef = useRef(onSupersededSuccess)
    const announceRef = useRef({ announce, own: ownsRefreshNotice })
    useEffect(() => {
        requestRef.current = request
        onSuccessRef.current = onSuccess
        onSupersededRef.current = onSupersededSuccess
        announceRef.current = { announce, own: ownsRefreshNotice }
    })

    useEffect(() => {
        return () => {
            controllerRef.current?.abort()
        }
    }, [scopeKey])

    const current = snapshot.scopeKey === scopeKey
    const status = current ? snapshot.status : IDLE
    const receipt = current ? snapshot.receipt : null
    const withdrawn = current && snapshot.withdrawn === true
    const outcomeUnknown =
        (status.kind === "pending" && snapshot.confirmed !== true) ||
        (status.kind === "error" && (status.error.kind === "network" || status.error.kind === "server"))
    useReportOutcomeUnknown(outcomeUnknown)

    const start = useCallback(
        (body: TBody, send: LastAttempt<TBody, TResult>["request"]): boolean => {
            if (status.kind === "pending" || sessionState.status !== "authenticated") {
                return false
            }
            const requestScope = scopeKey
            const attempt = ++attemptSeqRef.current
            inFlightRef.current = { attempt, scopeKey: requestScope }
            ownerRef.current = attempt
            const fingerprint = JSON.stringify(body)
            const reserved = reservationRef.current
            const key =
                reserved !== null &&
                reserved.scopeKey === requestScope &&
                reserved.fingerprint === fingerprint
                    ? reserved.key
                    : globalThis.crypto.randomUUID()
            reservationRef.current = { scopeKey: requestScope, fingerprint, key }

            const controller = new AbortController()
            controllerRef.current = controller
            setSnapshot({ scopeKey: requestScope, status: { kind: "pending" }, receipt: null })

            void (async () => {
                let result: TResult
                try {
                    result = await send(body, {
                        csrfToken: sessionState.bootstrap.csrf_token,
                        idempotencyKey: key,
                        signal: controller.signal,
                    })
                } catch (cause) {
                    if (controller.signal.aborted) {
                        return
                    }
                    if (inFlightRef.current?.attempt === attempt) inFlightRef.current = null
                    const wasDiscarded = discardedRef.current === attempt
                    if (wasDiscarded) discardedRef.current = null
                    // Replaced since (a reset and a new send): this answer says nothing about what is shown now.
                    if (ownerRef.current !== attempt) return
                    const error = classifyApiError(cause)
                    // Withdrawn while in flight and its answer was lost: its outcome is still unknown, but it is no
                    // longer the caller's to repeat. Nothing of it is kept; the error is reported as withdrawn so
                    // the caller can say the outcome is unknown instead of offering a retry.
                    if (wasDiscarded && (error.kind === "network" || error.kind === "server")) {
                        if (reservationRef.current?.key === key) reservationRef.current = null
                        if (unresolvedRef.current?.scopeKey === requestScope) unresolvedRef.current = null
                        setSnapshot({ scopeKey: requestScope, status: { kind: "error", error }, receipt: null, withdrawn: true })
                        return
                    }
                    if (error.kind === "expired") {
                        unresolvedRef.current = null
                        setSnapshot({ scopeKey: requestScope, status: IDLE, receipt: null })
                        reload()
                        return
                    }
                    // Only a lost answer leaves the write possibly applied; any other refusal is final.
                    unresolvedRef.current =
                        error.kind === "network" || error.kind === "server"
                            ? { body, scopeKey: requestScope, request: send }
                            : null
                    setSnapshot({ scopeKey: requestScope, status: { kind: "error", error }, receipt: null })
                    return
                }
                if (controller.signal.aborted) {
                    return
                }
                // Confirmed: the key and the body are spent, so nothing here can repeat the write.
                if (inFlightRef.current?.attempt === attempt) inFlightRef.current = null
                if (discardedRef.current === attempt) discardedRef.current = null
                const owns = ownerRef.current === attempt
                // The write is confirmed whoever owns the state now, so its own key is spent; a newer attempt's
                // reservation and unresolved body are left alone.
                if (owns || reservationRef.current?.key === key) reservationRef.current = null
                if (owns) unresolvedRef.current = null
                // Replaced since: the write is confirmed and its key spent, but the callback's effects (closing and
                // clearing the form, announcing, focus) belong to the current attempt, not this one. Only the
                // caller's read-only reconciliation may run.
                if (!owns) {
                    try {
                        onSupersededRef.current?.(result, body)
                    } catch {
                        // Reconciliation is best effort; the current attempt's state is unaffected.
                    }
                    return
                }
                // Confirmed: the status stays "pending" through the follow-up, but its outcome is now known.
                setSnapshot((snapshot) => ({ ...snapshot, confirmed: true }))
                // Anything but a completed read leaves the refresh unresolved: a superseded read
                // is only a promise that a newer one will answer.
                let refresh: "ok" | "failed" = "ok"
                try {
                    const outcome = await onSuccessRef.current?.(result, body)
                    if (outcome === "failed" || outcome === "superseded") {
                        refresh = "failed"
                    }
                } catch {
                    refresh = "failed"
                }
                if (controller.signal.aborted || ownerRef.current !== attempt) {
                    return
                }
                if (refresh === "failed" && !announceRef.current.own) {
                    announceRef.current.announce("Saved, but the latest data could not be loaded.")
                }
                setSnapshot({
                    scopeKey: requestScope,
                    status: refresh === "ok" ? { kind: "success" } : { kind: "confirmed", refresh: "failed" },
                    receipt: result,
                })
            })()
            return true
        },
        [status.kind, sessionState, scopeKey, reload],
    )

    const submit = useCallback(
        (body: TBody): SubmitResult => {
            const earlier = unresolvedRef.current
            if (earlier !== null && earlier.scopeKey === scopeKey) {
                const same = JSON.stringify(earlier.body) === JSON.stringify(body)
                if (same || holdUnresolved) {
                    if (!start(earlier.body, earlier.request)) return "ignored"
                    return same ? "sent" : "resolving-earlier"
                }
            }
            return start(body, requestRef.current) ? "sent" : "ignored"
        },
        [start, scopeKey, holdUnresolved],
    )

    const retry = useCallback(() => {
        const earlier = unresolvedRef.current
        if (earlier !== null && earlier.scopeKey === scopeKey) {
            start(earlier.body, earlier.request)
        }
    }, [start, scopeKey])

    const reset = useCallback(
        (expected?: AuthoringMutationStatus) => {
            setSnapshot((current) =>
                expected !== undefined && current.status !== expected
                    ? current
                    : { scopeKey, status: IDLE, receipt: null },
            )
        },
        [scopeKey],
    )

    const discard = useCallback(() => {
        // An attempt that already failed with an unknown outcome is not erased: its body and key go, but the fact
        // that it may have been applied stays visible as a withdrawn error (see `withdrawn`).
        const wasUnresolved = unresolvedRef.current?.scopeKey === scopeKey
        if (unresolvedRef.current?.scopeKey === scopeKey) unresolvedRef.current = null
        if (reservationRef.current?.scopeKey === scopeKey) reservationRef.current = null
        // An attempt still in flight cannot be called back: mark it, so that if it fails with an unknown
        // outcome it is not made retryable later (even if the caller's right has returned by then).
        if (inFlightRef.current?.scopeKey === scopeKey) discardedRef.current = inFlightRef.current.attempt
        setSnapshot((current) => {
            if (current.scopeKey === scopeKey && (current.status.kind === "pending" || current.withdrawn === true)) {
                return current
            }
            if (wasUnresolved && current.scopeKey === scopeKey && current.status.kind === "error") {
                return { scopeKey, status: current.status, receipt: null, withdrawn: true }
            }
            return { scopeKey, status: IDLE, receipt: null }
        })
    }, [scopeKey])

    return { status, receipt, submit, retry, reset, discard, withdrawn, outcomeUnknown }
}
