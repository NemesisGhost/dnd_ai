import { useEffect, useLayoutEffect, useState } from "react"

// Whether any write on screen has an outcome the portal does not know: sent and not yet answered, or
// its answer lost (it may have been applied). A leave warning then says "may not have been saved"
// instead of saying the input was not sent (docs/reference/portal-behavior.md, "Unsaved changes").
// `useAuthoringMutation` reports here; a guard only reads.

const waiting = new Set<object>()
const listeners = new Set<() => void>()

function notify(): void {
    for (const listener of listeners) listener()
}

export function useReportOutcomeUnknown(unknown: boolean): void {
    useLayoutEffect(() => {
        if (!unknown) return
        const token = {}
        waiting.add(token)
        notify()
        return () => {
            waiting.delete(token)
            notify()
        }
    }, [unknown])
}

// `asking` is whether the warning is on screen. Nothing is watched otherwise, so a write settling
// elsewhere never re-renders a page that is not asking.
export function useOutcomeUnknown(asking: boolean): boolean {
    const [, setSeen] = useState(0)
    useEffect(() => {
        if (!asking) return
        const listener = () => setSeen((seen) => seen + 1)
        listeners.add(listener)
        return () => {
            listeners.delete(listener)
        }
    }, [asking])
    return asking && waiting.size > 0
}
