import {
    useEffect,
} from "react"
import type {
    ReactNode,
} from "react"
import {
    useKnowledgeItems,
} from "../hooks/useKnowledgeItems"
import type {
    KnowledgeLifecycle,
    KnowledgePage,
    KnowledgePublication,
    KnowledgeView,
} from "../types/knowledge"

/** What the latest answer says this caller may do. `false` for both whenever the server refused or
 * the collection is not available, so an affordance never outlives the authority behind it. */
export interface KnowledgeBrowseAvailability {
    archive: boolean
    publication: boolean
}

interface KnowledgeItemsBoundaryProps {
    campaignId: string
    view: KnowledgeView
    characterId: string | null
    partyId: string | null
    query: string
    knowledgeType: string | null
    cursor?: string | null
    includePublic?: boolean
    lifecycle?: KnowledgeLifecycle
    /** Called when the server refuses a non-active lifecycle for this caller. */
    onLifecycleRejected?: () => void
    publication?: KnowledgePublication | null
    /** Called when the server refuses the publication filter (or its combination with a lifecycle). */
    onPublicationRejected?: () => void
    /** Called when the server no longer accepts the cursor of this request. */
    onCursorRejected?: () => void
    onAvailability?: (availability: KnowledgeBrowseAvailability) => void
    children: (
        page: KnowledgePage,
        refreshing: boolean,
        // The results shown are the previous ones, because the request for these filters or this
        // page failed: they are not current and must not be paged from.
        stale?: boolean,
    ) => ReactNode
}

export function KnowledgeItemsBoundary({
    campaignId,
    view,
    characterId,
    partyId,
    query,
    knowledgeType,
    cursor = null,
    includePublic = true,
    lifecycle = "active",
    onLifecycleRejected,
    publication = null,
    onPublicationRejected,
    onCursorRejected,
    onAvailability,
    children,
}: KnowledgeItemsBoundaryProps) {
    const { state, retry } =
        useKnowledgeItems(
            campaignId,
            view,
            characterId,
            partyId,
            query,
            knowledgeType,
            cursor,
            includePublic,
            lifecycle,
            publication,
        )

    const publicationRejected =
        state.status === "publication_rejected"
    const cursorRejected = state.status === "cursor_rejected"

    // Affordances follow the latest answer: a page grants them by its own flags (only an explicit
    // `true` counts), a refusal or an unavailable collection withdraws them. A failed read says nothing.
    const page =
        state.status === "success" || state.status === "refreshing" ? state.page : null
    const withdrawn =
        state.status === "unavailable" ||
        state.status === "lifecycle_rejected" ||
        state.status === "publication_rejected" ||
        state.status === "cursor_rejected"
    const archiveAvailable = page?.archive_browse_available === true
    const publicationAvailable = page?.publication_browse_available === true
    const knownAvailability = page !== null || withdrawn

    useEffect(() => {
        if (knownAvailability) {
            onAvailability?.({ archive: archiveAvailable, publication: publicationAvailable })
        }
    }, [knownAvailability, archiveAvailable, publicationAvailable, onAvailability])

    useEffect(() => {
        if (publicationRejected) {
            onPublicationRejected?.()
        }
    }, [publicationRejected, onPublicationRejected])

    useEffect(() => {
        if (cursorRejected) {
            onCursorRejected?.()
        }
    }, [cursorRejected, onCursorRejected])

    const lifecycleRejected =
        state.status === "lifecycle_rejected"

    useEffect(() => {
        if (lifecycleRejected) {
            onLifecycleRejected?.()
        }
    }, [lifecycleRejected, onLifecycleRejected])

    if (
        state.status === "loading" ||
        state.status === "lifecycle_rejected" ||
        state.status === "publication_rejected" ||
        state.status === "cursor_rejected"
    ) {
        return (
            <div
                role="region"
                aria-label="Knowledge results"
                aria-busy="true"
            >
                <h2>Loading knowledge</h2>
                <p>
                    Loading the latest authorized
                    knowledge.
                </p>
            </div>
        )
    }

    if (state.status === "unavailable") {
        return (
            <div
                role="region"
                aria-label="Knowledge results"
            >
                <h2>Knowledge unavailable</h2>
                <p>
                    The requested knowledge is not
                    available.
                </p>
            </div>
        )
    }

    if (state.status === "error" && state.page !== undefined) {
        return (
            <>
                <div role="alert" className="knowledge-page__stale">
                    <p>
                        These are the previous results. The knowledge you asked for could
                        not be loaded.
                    </p>
                    <button
                        type="button"
                        onClick={retry}
                    >
                        Try again
                    </button>
                </div>
                {children(state.page, false, true)}
            </>
        )
    }

    if (state.status === "error") {
        return (
            <div
                role="region"
                aria-label="Knowledge results"
            >
                <h2>
                    Knowledge information unavailable
                </h2>

                <p>
                    The portal could not load the
                    knowledge information. Try again.
                </p>

                <button
                    type="button"
                    onClick={retry}
                >
                    Try again
                </button>
            </div>
        )
    }

    return (
        <>
            {children(
                state.page,
                state.status === "refreshing",
            )}
        </>
    )
}