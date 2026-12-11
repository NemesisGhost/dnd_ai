import { useCallback } from "react"
import { useSearchParams } from "react-router"
import type {
    KnowledgeLifecycle,
    KnowledgePublication,
    KnowledgeView,
} from "../types/knowledge"

export const KNOWLEDGE_VIEWS: readonly KnowledgeView[] = [
    "known",
    "rumors",
    "party_shared",
    "character_private",
    "recent",
    "public",
]

export const KNOWLEDGE_LIFECYCLES: readonly KnowledgeLifecycle[] = ["active", "archived", "all"]

export const KNOWLEDGE_PUBLICATIONS: readonly KnowledgePublication[] = ["published", "unpublished"]

export function parseKnowledgeView(value: string | null): KnowledgeView | null {
    return KNOWLEDGE_VIEWS.find((view) => view === value) ?? null
}

export function parseKnowledgeLifecycle(value: string | null): KnowledgeLifecycle | null {
    return KNOWLEDGE_LIFECYCLES.find((lifecycle) => lifecycle === value) ?? null
}

export function parseKnowledgePublication(value: string | null): KnowledgePublication | null {
    return KNOWLEDGE_PUBLICATIONS.find((publication) => publication === value) ?? null
}

// The keys this hook owns. Every other key in the address (the party perspective) is carried through
// every change untouched: it is a perspective, not list state.
const MANAGED_KEYS = ["view", "q", "lifecycle", "publication", "include_public", "cursor"] as const

export interface KnowledgeBrowseState {
    view: KnowledgeView
    query: string
    lifecycle: KnowledgeLifecycle
    /** What is requested: never `unpublished` (or any value) beside a non-active lifecycle. */
    publication: KnowledgePublication | null
    includePublic: boolean
    /** The cursors that produced the pages after the first, oldest first (the list API pages
     * forward only), so Previous, a reload and a deep link all keep the page. */
    cursors: readonly string[]
    cursor: string | null
    pageNumber: number
    /** The address carries a value this page does not accept (unknown, or a combination the server
     * refuses): it is replaced, not pushed, with what this page understands. */
    needsCleanup: boolean
    /** The list's own state as a `?` query string (empty when it is all defaults), without the
     * perspective: what a claim opened from here records so a return reopens this page. */
    listSearch: string
    setView: (view: KnowledgeView) => void
    setQuery: (query: string) => void
    setLifecycle: (lifecycle: KnowledgeLifecycle) => void
    setPublication: (publication: KnowledgePublication | null) => void
    setIncludePublic: (includePublic: boolean) => void
    goToNextPage: (nextCursor: string) => void
    goToPreviousPage: () => void
    /** Back to the first page with the same filters (replace): a cursor the server no longer accepts. */
    restartPaging: () => void
    /** Drop the publication filter (replace): the server refused it. */
    dropPublication: () => void
    /** Replace the address with its accepted form (replace). */
    cleanAddress: () => void
}

interface Inputs {
    view: KnowledgeView
    query: string
    lifecycle: KnowledgeLifecycle
    publication: KnowledgePublication | null
    includePublic: boolean
    cursors: readonly string[]
}

function writeInputs(parameters: URLSearchParams, inputs: Inputs): void {
    for (const key of MANAGED_KEYS) parameters.delete(key)
    if (inputs.view !== "known") parameters.set("view", inputs.view)
    if (inputs.query !== "") parameters.set("q", inputs.query)
    if (inputs.lifecycle !== "active") parameters.set("lifecycle", inputs.lifecycle)
    if (inputs.publication !== null) parameters.set("publication", inputs.publication)
    // Written only for the explicit opt-out, as the request is.
    if (!inputs.includePublic) parameters.set("include_public", "false")
    for (const cursor of inputs.cursors) parameters.append("cursor", cursor)
}

function listSearchOf(inputs: Inputs): string {
    const parameters = new URLSearchParams()
    writeInputs(parameters, inputs)
    const text = parameters.toString()
    return text === "" ? "" : `?${text}`
}

// The Knowledge list's view, search, lifecycle, publication filter, public opt-out and page trail
// live in the address, the way the Characters and World browsers' do: opening a claim and coming
// back, Back and Forward, a reload and a deep link all reproduce the same page. A search keystroke
// replaces the entry; any other change pushes one. Every filter change starts again at the first
// page, because a cursor belongs to exactly the request that issued it.
export function useKnowledgeBrowseState(entryState?: unknown): KnowledgeBrowseState {
    const [params, setParams] = useSearchParams()

    const rawView = params.get("view")
    const rawLifecycle = params.get("lifecycle")
    const rawPublication = params.get("publication")
    const rawIncludePublic = params.get("include_public")
    const rawCursors = params.getAll("cursor")

    const view = parseKnowledgeView(rawView) ?? "known"
    const lifecycle = parseKnowledgeLifecycle(rawLifecycle) ?? "active"
    const parsedPublication = parseKnowledgePublication(rawPublication)
    // Archive browsing is published history: no publication value means anything beside it, so the
    // refused combination is never requested.
    const publication = lifecycle === "active" ? parsedPublication : null
    const query = params.get("q") ?? ""
    const includePublic = rawIncludePublic !== "false"
    const cursors = rawCursors.filter((cursor) => cursor !== "")

    const needsCleanup =
        (rawView !== null && parseKnowledgeView(rawView) === null) ||
        (rawLifecycle !== null && parseKnowledgeLifecycle(rawLifecycle) === null) ||
        (rawPublication !== null && publication === null) ||
        (rawIncludePublic !== null && rawIncludePublic !== "false") ||
        rawCursors.some((cursor) => cursor === "")

    const current: Inputs = { view, query, lifecycle, publication, includePublic, cursors }

    const navigateTo = useCallback(
        (next: Inputs, replace: boolean) =>
            setParams(
                (previous) => {
                    const parameters = new URLSearchParams(previous)
                    writeInputs(parameters, next)
                    return parameters
                },
                { replace, state: entryState },
            ),
        [setParams, entryState],
    )

    const restartPaging = useCallback(
        () => navigateTo({ ...current, cursors: [] }, true),
        // `current` is rebuilt every render from the address; its parts are the dependencies.
        // eslint-disable-next-line react-hooks/exhaustive-deps
        [navigateTo, view, query, lifecycle, publication, includePublic],
    )

    return {
        ...current,
        cursor: cursors.length > 0 ? cursors[cursors.length - 1]! : null,
        pageNumber: cursors.length + 1,
        needsCleanup,
        listSearch: listSearchOf(current),
        setView: (next) => navigateTo({ ...current, view: next, cursors: [] }, false),
        setQuery: (next) => navigateTo({ ...current, query: next, cursors: [] }, true),
        setLifecycle: (next) =>
            navigateTo(
                {
                    ...current,
                    lifecycle: next,
                    // Chosen together, so the refused combination is never in the address.
                    publication: next === "active" ? current.publication : null,
                    cursors: [],
                },
                false,
            ),
        setPublication: (next) => navigateTo({ ...current, publication: next, cursors: [] }, false),
        setIncludePublic: (next) => navigateTo({ ...current, includePublic: next, cursors: [] }, false),
        goToNextPage: (nextCursor) => navigateTo({ ...current, cursors: [...cursors, nextCursor] }, false),
        goToPreviousPage: () => navigateTo({ ...current, cursors: cursors.slice(0, -1) }, false),
        restartPaging,
        dropPublication: () => navigateTo({ ...current, publication: null, cursors: [] }, true),
        cleanAddress: () => navigateTo(current, true),
    }
}
