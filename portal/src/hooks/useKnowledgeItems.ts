import {
    useCallback,
    useEffect,
    useState,
} from "react"
import {
    fetchKnowledgeItems,
    KnowledgeRequestError,
} from "../api/knowledge"
import {
    useSession,
} from "../context/SessionContext"
import { usePartyNotFoundEpisodes } from "./usePartyScopeRecovery"
import type {
    KnowledgeLifecycle,
    KnowledgePage,
    KnowledgePublication,
    KnowledgeView,
} from "../types/knowledge"

export type KnowledgeItemsState =
    | {
        status: "loading"
    }
    | {
        status: "success"
        page: KnowledgePage
    }
    | {
        status: "refreshing"
        page: KnowledgePage
    }
    | {
        status: "unavailable"
    }
    | {
        // The server refused a non-active lifecycle (archive browsing is not allowed for this
        // caller): the page falls back to the active list rather than showing a dead end.
        status: "lifecycle_rejected"
    }
    | {
        // The server refused the publication filter (the caller may not use it, or the address
        // combined it with archive browsing): the page drops the filter and says so.
        status: "publication_rejected"
    }
    | {
        // The server no longer accepts the cursor (a list issued before a filter or an upgrade): the
        // page starts again from its first page and says so. It is never retried as it was.
        status: "cursor_rejected"
    }
    | {
        // A read that failed. `page` is the previous results of the same collection when there were
        // any: they stay on screen, labelled as not current, beside the error and Retry.
        status: "error"
        error: unknown
        page?: KnowledgePage
    }

export interface UseKnowledgeItemsResult {
    state: KnowledgeItemsState
    /** Repeats the identical failed GET (same filters, same cursor). It never issues any other request. */
    retry: () => void
}

interface KnowledgeItemsScope {
    campaignId: string
    view: KnowledgeView
    characterId: string | null
    partyId: string | null
    query: string
    knowledgeType: string | null
    cursor: string | null
    includePublic: boolean
    lifecycle: KnowledgeLifecycle
    publication: KnowledgePublication | null
    requestVersion: number
}

interface KnowledgeItemsSnapshot extends KnowledgeItemsScope {
    state: KnowledgeItemsState
}

const initialState: KnowledgeItemsState = {
    status: "loading",
}

function retainedPage(
    state: KnowledgeItemsState,
): KnowledgePage | null {
    if (state.status === "error") {
        return state.page ?? null
    }
    return state.status === "success" ||
        state.status === "refreshing"
        ? state.page
        : null
}

// Whether two requests are the same collection for authorization: a different campaign, view,
// perspective, lifecycle or publication filter is never a refinement, so results are not carried
// across it (they would be mislabelled, or protected).
function sameCollection(a: KnowledgeItemsScope, b: KnowledgeItemsScope): boolean {
    return (
        a.campaignId === b.campaignId &&
        a.lifecycle === b.lifecycle &&
        a.publication === b.publication &&
        a.view === b.view &&
        a.characterId === b.characterId &&
        a.partyId === b.partyId
    )
}

export function useKnowledgeItems(
    campaignId: string,
    view: KnowledgeView,
    characterId: string | null,
    partyId: string | null,
    query: string,
    knowledgeType: string | null,
    cursor: string | null = null,
    includePublic = true,
    lifecycle: KnowledgeLifecycle = "active",
    publication: KnowledgePublication | null = null,
): UseKnowledgeItemsResult {
    const { reload } = useSession()
    const partyEpisode = usePartyNotFoundEpisodes()

    const [requestVersion, setRequestVersion] =
        useState(0)

    const [snapshot, setSnapshot] =
        useState<KnowledgeItemsSnapshot>(() => ({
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
            requestVersion: 0,
            state: initialState,
        }))

    const retry = useCallback(() => {
        setRequestVersion(
            (currentVersion) =>
                currentVersion + 1,
        )
    }, [])

    const request: KnowledgeItemsScope = {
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
        requestVersion,
    }

    const snapshotMatchesRequest =
        sameCollection(snapshot, request) &&
        snapshot.query === query &&
        snapshot.knowledgeType === knowledgeType &&
        snapshot.cursor === cursor &&
        snapshot.includePublic === includePublic &&
        snapshot.requestVersion === requestVersion

    const previousPage =
        retainedPage(snapshot.state)

    const state: KnowledgeItemsState =
        snapshotMatchesRequest
            ? snapshot.state
            : sameCollection(snapshot, request) &&
                previousPage !== null
                ? {
                    status: "refreshing",
                    page: previousPage,
                }
                : initialState

    useEffect(() => {
        const controller =
            new AbortController()
        const scope: KnowledgeItemsScope = {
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
            requestVersion,
        }
        const settle = (next: KnowledgeItemsState) =>
            setSnapshot({ ...scope, state: next })

        void fetchKnowledgeItems(
            campaignId,
            {
                view,
                characterId,
                partyId,
                query,
                knowledgeType,
                cursor,
                includePublic,
                lifecycle,
                publication,
            },
            controller.signal,
        )
            .then((page) => {
                if (
                    controller.signal.aborted
                ) {
                    return
                }

                settle({
                    status: "success",
                    page,
                })
            })
            .catch((error: unknown) => {
                if (
                    controller.signal.aborted
                ) {
                    return
                }

                if (
                    error instanceof
                    DOMException &&
                    error.name ===
                    "AbortError"
                ) {
                    return
                }

                const refusal =
                    error instanceof KnowledgeRequestError
                        ? error
                        : null

                if (refusal !== null && refusal.status === 401) {
                    settle(initialState)
                    void reload()
                    return
                }

                if (refusal !== null && refusal.status === 403) {
                    // Check order of the server: the lifecycle refusal comes before the publication one.
                    if (refusal.code === "publication_browse_forbidden") {
                        settle({ status: "publication_rejected" })
                        return
                    }
                    if (
                        refusal.code === "archive_browse_forbidden" ||
                        (refusal.code === null && lifecycle !== "active")
                    ) {
                        settle({ status: "lifecycle_rejected" })
                        return
                    }
                }

                if (
                    refusal !== null &&
                    refusal.status === 422 &&
                    refusal.code === "publication_lifecycle_conflict"
                ) {
                    settle({ status: "publication_rejected" })
                    return
                }

                // A cursor the server no longer accepts for this request (mismatched or malformed):
                // only when this request carried one, and never retried with the same cursor.
                if (
                    refusal !== null &&
                    cursor !== null &&
                    ((refusal.status === 400 && refusal.code === "cursor_filter_mismatch") ||
                        (refusal.status === 422 && refusal.code === "invalid_cursor"))
                ) {
                    settle({ status: "cursor_rejected" })
                    return
                }

                // A party-scoped 404 may mean the party is no longer authorized: the party's results
                // are dropped at once (no "refreshing" page is kept), eligibility is refreshed once
                // for this episode, and the page then re-derives its selection or this stays an
                // ordinary "unavailable".
                if (
                    refusal !== null &&
                    refusal.status === 404 &&
                    characterId !== null &&
                    partyId !== null
                ) {
                    settle(initialState)
                    void partyEpisode(
                        [
                            campaignId,
                            view,
                            characterId,
                            partyId,
                            query,
                            knowledgeType,
                            cursor,
                            includePublic,
                            lifecycle,
                            publication ?? "",
                            requestVersion,
                        ].join("|"),
                    ).then((outcome) => {
                        if (controller.signal.aborted) {
                            return
                        }

                        settle(
                            outcome === "failed"
                                ? { status: "error", error }
                                : { status: "unavailable" },
                        )
                    })
                    return
                }

                if (
                    refusal !== null &&
                    (refusal.status === 403 ||
                        refusal.status === 404)
                ) {
                    settle({ status: "unavailable" })
                    return
                }

                // A failed read keeps the previous results of the same collection on screen (as
                // not current) so the person is not left with nothing.
                setSnapshot((previous) => ({
                    ...scope,
                    state: {
                        status: "error",
                        error,
                        ...(sameCollection(previous, scope) && retainedPage(previous.state) !== null
                            ? { page: retainedPage(previous.state)! }
                            : {}),
                    },
                }))
            })

        return () => {
            controller.abort()
        }
    }, [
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
        requestVersion,
        partyEpisode,
        reload,
    ])

    return {
        state,
        retry,
    }
}
