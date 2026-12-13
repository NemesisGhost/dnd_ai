import { useCallback, useEffect, useState } from "react"
import type { AuthoringMutationStatus } from "../../hooks/useAuthoringMutation"

// What one part of a page has typed and not sent, reported by name to the page's one guard.
export type ReportUnsaved = (source: string, labels: string[]) => void

// The page side: one record per reporting part, merged into the labels the guard names.
export function useUnsavedRegistry(): { labels: string[]; report: ReportUnsaved } {
    const [unsaved, setUnsaved] = useState<Record<string, string[]>>({})
    const report = useCallback<ReportUnsaved>((source, labels) => {
        setUnsaved((current) => {
            const before = current[source] ?? []
            if (before.join("|") === labels.join("|")) return current
            const next = { ...current }
            if (labels.length === 0) delete next[source]
            else next[source] = labels
            return next
        })
    }, [])
    return { labels: [...new Set(Object.values(unsaved).flat())], report }
}

// The part side: reports its labels whenever they change and withdraws them when it goes away.
export function useReportUnsaved(onUnsaved: ReportUnsaved | undefined, source: string, labels: string[]): void {
    const key = labels.join("|")
    useEffect(() => {
        onUnsaved?.(source, key === "" ? [] : key.split("|"))
    }, [onUnsaved, source, key])
    useEffect(() => () => onUnsaved?.(source, []), [onUnsaved, source])
}

// A write whose answer is still awaited, or was lost (it may have been applied): leaving would strand it.
export function isUnresolved(status: AuthoringMutationStatus): boolean {
    return (
        status.kind === "pending" ||
        (status.kind === "error" && (status.error.kind === "network" || status.error.kind === "server"))
    )
}
