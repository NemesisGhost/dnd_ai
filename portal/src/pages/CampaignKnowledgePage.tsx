import {
    useCallback,
    useEffect,
    useRef,
    useState,
} from "react"
import {
    useLocation,
    useParams,
    useSearchParams,
} from "react-router"
import { continuedListState, retainedState } from "../navigation/breadcrumbModel"
import {
    CardGrid,
} from "../components/CardGrid"
import {
    KnowledgeCard,
} from "../components/KnowledgeCard"
import {
    KnowledgeItemsBoundary,
} from "../components/KnowledgeItemsBoundary"
import type { KnowledgeBrowseAvailability } from "../components/KnowledgeItemsBoundary"
import {
    UpdatingIndicator,
} from "../components/UpdatingIndicator"
import {
    usePerspective,
} from "../context/CharacterPerspectiveContext"
import {
    useSession,
} from "../context/SessionContext"
import { useKnowledgeBrowseState } from "../hooks/useKnowledgeBrowseState"
import { takeOpenedClaim } from "../navigation/knowledgeReturnFocus"
import type {
    KnowledgeLifecycle,
    KnowledgePage as KnowledgeResultsPage,
    KnowledgePublication,
} from "../types/knowledge"
import { partyMembershipUndetermined, resolveAuthorizedParties } from "../utils/authorizedParties"
import PlaceholderPage from "./PlaceholderPage"
import { KnowledgePage } from "./KnowledgePage"

// Short debounce: long enough to collapse per-keystroke requests, short
// enough that live search still feels immediate. Only the request start is
// delayed — KnowledgeItemsBoundary/useKnowledgeItems keep the previous
// results visible (as "refreshing") while the new one is in flight.
const SEARCH_DEBOUNCE_MS = 180

const PUBLICATION_REFUSED_NOTICE =
    "Filtering by publication is no longer available to you; showing all claims you can see."
const CURSOR_RESET_NOTICE = "The list changed; showing the first page."
const CLAIM_GONE_NOTICE = "The claim you opened is no longer on this page."

interface KnowledgeItemListProps {
    campaignId: string
    characterId: string | null
    partyId: string | null
    page: KnowledgeResultsPage
    refreshing: boolean
    /** These are the previous results (the read for this page failed): not to be paged from. */
    stale: boolean
    lifecycle: KnowledgeLifecycle
    publication: KnowledgePublication | null
    pageNumber: number
    /** The router state for a claim opened from here: the task with this list's own filters and page. */
    linkState: object | undefined
    onNextPage: () => void
    onPreviousPage: () => void
    onClaimGone: () => void
}

function emptyText(lifecycle: KnowledgeLifecycle, publication: KnowledgePublication | null) {
    if (publication === "unpublished") {
        return (
            <>
                <p>No unpublished claims match.</p>
                <p>
                    Unpublished claims are listed under Known and Rumors without a party filter, because
                    nobody can know a claim until it is published.
                </p>
            </>
        )
    }
    return (
        <p>
            {lifecycle === "archived"
                ? "No archived knowledge matches the current search."
                : "No knowledge matches the current search."}
        </p>
    )
}

function KnowledgeItemList({
    campaignId,
    characterId,
    partyId,
    page,
    refreshing,
    stale,
    lifecycle,
    publication,
    pageNumber,
    linkState,
    onNextPage,
    onPreviousPage,
    onClaimGone,
}: KnowledgeItemListProps) {
    const location = useLocation()
    const regionRef = useRef<HTMLDivElement>(null)
    const headingRef = useRef<HTMLHeadingElement>(null)
    const settled = !refreshing && !stale
    const address = location.pathname + location.search

    // Return focus: only the list the opened claim was left from, once its page has settled. A reload,
    // another address, or a refresh of a list that was never left finds nothing remembered and moves nothing.
    useEffect(() => {
        if (!settled) return
        const claimId = takeOpenedClaim(campaignId, address)
        if (claimId === null) return
        const link = Array.from(
            regionRef.current?.querySelectorAll<HTMLAnchorElement>("a.entity-card__link") ?? [],
        ).find((anchor) =>
            anchor.pathname.startsWith(
                `/app/${encodeURIComponent(campaignId)}/knowledge/${encodeURIComponent(claimId)}`,
            ),
        )
        if (link !== undefined) {
            link.focus()
        } else {
            headingRef.current?.focus()
            onClaimGone()
        }
        // The claim list is settled once per address; the callbacks are not triggers.
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [settled, address, campaignId])

    return (
        <div
            ref={regionRef}
            role="region"
            aria-label="Knowledge results"
            aria-busy={refreshing}
        >
            {refreshing && <UpdatingIndicator />}

            <h2 ref={headingRef} tabIndex={-1}>
                Results{pageNumber > 1 ? ` — page ${pageNumber}` : ""}
            </h2>

            {page.items.length > 0 ? (
                <CardGrid
                    ariaLabel="Knowledge items"
                    className="knowledge-card-grid"
                >
                    {page.items.map((item) => (
                        <KnowledgeCard
                            key={item.knowledge_item_id}
                            campaignId={campaignId}
                            item={item}
                            characterId={characterId}
                            partyId={partyId}
                            linkState={linkState}
                        />
                    ))}
                </CardGrid>
            ) : (
                emptyText(lifecycle, publication)
            )}

            {(pageNumber > 1 || page.next_cursor !== null) && (
                <div className="knowledge-page__pager">
                    {pageNumber > 1 && (
                        <button
                            type="button"
                            disabled={refreshing}
                            onClick={onPreviousPage}
                        >
                            Previous page
                        </button>
                    )}
                    {page.next_cursor !== null && (
                        <button
                            type="button"
                            disabled={!settled}
                            onClick={onNextPage}
                        >
                            Next page
                        </button>
                    )}
                </div>
            )}
        </div>
    )
}

interface CampaignKnowledgeContentProps {
    campaignId: string
}

function setOrRemove(
    parameters: URLSearchParams,
    key: string,
    value: string | null,
) {
    if (value === null || value === "") {
        parameters.delete(key)
    } else {
        parameters.set(key, value)
    }
}

function CampaignKnowledgeContent({
    campaignId,
}: CampaignKnowledgeContentProps) {
    const { getSelectedCharacterId } = usePerspective()
    const characterId = getSelectedCharacterId(campaignId)

    const { state: sessionState } = useSession()
    const parties = resolveAuthorizedParties(
        sessionState,
        campaignId,
        characterId,
    )

    // Only with a character selected: without one there is no party perspective to be undetermined.
    const partiesUndetermined =
        characterId !== null && partyMembershipUndetermined(sessionState, campaignId)

    const [searchParams, setSearchParams] = useSearchParams()
    // Filter, search and party changes stay in the task the list was opened in. Only the validated
    // task is carried (retainedState), never the rest of the entry's state.
    const { pathname, state: locationState } = useLocation()
    const entryState = retainedState(pathname, locationState) ?? undefined
    // View, search, lifecycle, publication, the public opt-out and the page trail all live in the
    // address, so Back, a reload and a deep link reproduce the list. The party is the perspective.
    const browse = useKnowledgeBrowseState(entryState)
    // The latest state for callbacks that must stay stable (recovery, the search debounce).
    const browseRef = useRef(browse)
    useEffect(() => {
        browseRef.current = browse
    })
    const { view, lifecycle, publication, includePublic, query: debouncedQuery } = browse
    const addressPartyId = searchParams.get("party_id")

    // A party that is not (or no longer) authorized for the selected character is no filter at
    // all; the address is cleaned below.
    const partyId =
        addressPartyId !== null &&
            parties.some(
                (party) => party.party_id === addressPartyId,
            )
            ? addressPartyId
            : null

    const [searchInputValue, setSearchInputValue] =
        useState(debouncedQuery)
    // What the server offers this caller, learned from the latest answer it gave.
    const [availability, setAvailability] = useState<KnowledgeBrowseAvailability>({
        archive: false,
        publication: false,
    })
    // What the page did for the reader that they did not ask for, said once in the status region.
    const [notice, setNotice] = useState<string | null>(null)

    const updatePartyAddress = useCallback(
        (nextPartyId: string | null, replace: boolean) => {
            setSearchParams(
                (previous) => {
                    const next = new URLSearchParams(previous)
                    setOrRemove(next, "party_id", nextPartyId)
                    // A cursor belongs to one request: a different party is a different request.
                    next.delete("cursor")
                    return next
                },
                { replace, state: entryState },
            )
        },
        [setSearchParams, entryState],
    )

    useEffect(() => {
        if (addressPartyId !== null && partyId === null) {
            updatePartyAddress(null, true)
        }
    }, [addressPartyId, partyId, updatePartyAddress])

    // An unknown or refused value in the address is replaced with what this page understands.
    useEffect(() => {
        if (browse.needsCleanup) {
            browseRef.current.cleanAddress()
        }
    }, [browse.needsCleanup])

    // The last query this page wrote to the address; a different one arriving (Back/Forward)
    // is shown in the search box.
    const committedQuery = useRef(debouncedQuery)

    useEffect(() => {
        if (debouncedQuery !== committedQuery.current) {
            committedQuery.current = debouncedQuery
            setSearchInputValue(debouncedQuery)
        }
    }, [debouncedQuery])

    useEffect(() => {
        if (searchInputValue === debouncedQuery) {
            return
        }

        const timeoutId = window.setTimeout(() => {
            committedQuery.current = searchInputValue
            browseRef.current.setQuery(searchInputValue)
        }, SEARCH_DEBOUNCE_MS)

        return () => window.clearTimeout(timeoutId)
    }, [searchInputValue, debouncedQuery])

    // The server refused archive browsing for this caller (a hand-edited address, or a role
    // withdrawn since): fall back to the active list.
    const handleLifecycleRejected = useCallback(() => {
        setAvailability((previous) => ({ ...previous, archive: false }))
        browseRef.current.setLifecycle("active")
    }, [])

    // The publication filter is refused (a hand-edited address, a role withdrawn since): the unfiltered
    // list is loaded instead, and the reader is told. Focus stays where it is.
    const handlePublicationRejected = useCallback(() => {
        setAvailability((previous) => ({ ...previous, publication: false }))
        setNotice(PUBLICATION_REFUSED_NOTICE)
        browseRef.current.dropPublication()
    }, [])

    // The cursor no longer belongs to this request (an address from before a change, or edited): the
    // first page of the same filters is loaded, once, and the reader is told.
    const handleCursorRejected = useCallback(() => {
        setNotice(CURSOR_RESET_NOTICE)
        browseRef.current.restartPaging()
    }, [])

    const handleClaimGone = useCallback(() => setNotice(CLAIM_GONE_NOTICE), [])

    // A claim opened from here records this list's own filters and page (never the party perspective,
    // which the claim page's breadcrumb re-adds), so returning reopens the same page.
    const linkState =
        continuedListState(pathname, locationState, browse.listSearch) ?? undefined

    function userChange(change: () => void) {
        setNotice(null)
        change()
    }

    return (
        <KnowledgePage
            campaignId={campaignId}
            view={view}
            query={searchInputValue}
            partyId={partyId}
            parties={parties}
            partiesUndetermined={partiesUndetermined}
            includePublic={includePublic}
            archiveBrowseAvailable={availability.archive}
            lifecycle={lifecycle}
            publicationBrowseAvailable={availability.publication}
            publication={publication}
            notice={notice}
            onViewChange={(next) => userChange(() => browse.setView(next))}
            onQueryChange={setSearchInputValue}
            onPartyChange={(next) => userChange(() => updatePartyAddress(next, false))}
            onIncludePublicChange={(next) => userChange(() => browse.setIncludePublic(next))}
            onLifecycleChange={(next) => userChange(() => browse.setLifecycle(next))}
            onPublicationChange={(next) => userChange(() => browse.setPublication(next))}
        >
            <KnowledgeItemsBoundary
                campaignId={campaignId}
                view={view}
                characterId={characterId}
                partyId={partyId}
                query={debouncedQuery}
                knowledgeType={null}
                cursor={browse.cursor}
                // The Public view *is* the public-only filter, so the
                // opt-out never applies to it.
                includePublic={includePublic || view === "public"}
                lifecycle={lifecycle}
                publication={publication}
                onLifecycleRejected={handleLifecycleRejected}
                onPublicationRejected={handlePublicationRejected}
                onCursorRejected={handleCursorRejected}
                onAvailability={setAvailability}
            >
                {(page, refreshing, stale = false) => (
                    <KnowledgeItemList
                        campaignId={campaignId}
                        characterId={characterId}
                        partyId={partyId}
                        page={page}
                        refreshing={refreshing}
                        stale={stale}
                        lifecycle={lifecycle}
                        publication={publication}
                        pageNumber={browse.pageNumber}
                        linkState={linkState}
                        onNextPage={() => {
                            if (page.next_cursor !== null) browse.goToNextPage(page.next_cursor)
                        }}
                        onPreviousPage={browse.goToPreviousPage}
                        onClaimGone={handleClaimGone}
                    />
                )}
            </KnowledgeItemsBoundary>
        </KnowledgePage>
    )
}

export function CampaignKnowledgePage() {
    const { campaignId } =
        useParams<{ campaignId: string }>()

    if (campaignId === undefined) {
        return (
            <PlaceholderPage
                title="Knowledge unavailable"
                description="The requested knowledge is not available."
            />
        )
    }

    return (
        <CampaignKnowledgeContent
            key={campaignId}
            campaignId={campaignId}
        />
    )
}
