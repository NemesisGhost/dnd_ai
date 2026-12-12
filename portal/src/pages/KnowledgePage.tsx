import { useId } from "react"
import type { ReactNode } from "react"
import { Link } from "react-router"
import { MembershipClockUnsetNotice } from "../components/MembershipClockUnsetNotice"
import { useCampaignCapability } from "../hooks/useCampaignCapability"
import { useTaskLinkState } from "../navigation/useTaskLinkState"
import type { AuthorizedParty } from "../types/bootstrap"
import type { KnowledgeLifecycle, KnowledgePublication, KnowledgeView } from "../types/knowledge"

interface KnowledgePageProps {
    campaignId: string
    view: KnowledgeView
    query: string
    partyId: string | null
    parties: AuthorizedParty[]
    /** The campaign has no effective clock (and a character is selected): no parties then means undetermined. */
    partiesUndetermined?: boolean
    includePublic: boolean
    onViewChange: (view: KnowledgeView) => void
    onQueryChange: (query: string) => void
    onPartyChange: (partyId: string | null) => void
    onIncludePublicChange: (includePublic: boolean) => void
    /** The server's `archive_browse_available`. The Lifecycle filter exists only when true. */
    archiveBrowseAvailable?: boolean
    lifecycle?: KnowledgeLifecycle
    onLifecycleChange?: (lifecycle: KnowledgeLifecycle) => void
    /** The server's `publication_browse_available`. The Publication filter exists only when true. */
    publicationBrowseAvailable?: boolean
    /** The publication filter in effect (never set beside a non-active lifecycle). */
    publication?: KnowledgePublication | null
    onPublicationChange?: (publication: KnowledgePublication | null) => void
    /** A one-time notice about what the page just did for the reader (a refused filter dropped). */
    notice?: string | null
    children: ReactNode
}

interface ViewOption {
    value: KnowledgeView
    label: string
}

const viewOptions: ViewOption[] = [
    { value: "known", label: "Known" },
    { value: "rumors", label: "Rumors" },
    { value: "party_shared", label: "Party shared" },
    { value: "character_private", label: "Character private" },
    { value: "recent", label: "Recent" },
    { value: "public", label: "Public only" },
]

const publicationOptions: { value: KnowledgePublication | ""; label: string }[] = [
    { value: "", label: "All" },
    { value: "published", label: "Published" },
    { value: "unpublished", label: "Unpublished" },
]

const lifecycleOptions: { value: KnowledgeLifecycle; label: string }[] = [
    { value: "active", label: "Active" },
    { value: "archived", label: "Archived" },
    { value: "all", label: "All" },
]

// New claim, from the list, is a step of the task the list is the page of. Its own component so the
// router is only needed where the link is.
function NewClaimLink({ campaignId }: { campaignId: string }) {
    const taskState = useTaskLinkState()
    return (
        <Link
            className="authoring-button"
            to={`/app/${encodeURIComponent(campaignId)}/knowledge/new`}
            state={taskState}
        >
            New claim
        </Link>
    )
}

// Archived drafts are not published history, so they are not listed here: they are in the review
// queue's Archived filter. A step of the task the list is the page of. Its own component so the router
// is only needed where the link is.
function ArchivedDraftsLink({ campaignId }: { campaignId: string }) {
    const taskState = useTaskLinkState()
    return (
        <Link to={`/app/${encodeURIComponent(campaignId)}/review?status=archived`} state={taskState}>
            review queue&apos;s Archived filter
        </Link>
    )
}

export function KnowledgePage({
    campaignId,
    view,
    query,
    partyId,
    parties,
    partiesUndetermined = false,
    includePublic,
    onViewChange,
    onQueryChange,
    onPartyChange,
    onIncludePublicChange,
    archiveBrowseAvailable = false,
    lifecycle = "active",
    onLifecycleChange,
    publicationBrowseAvailable = false,
    publication = null,
    onPublicationChange,
    notice = null,
    children,
}: KnowledgePageProps) {
    const canAuthor = useCampaignCapability(campaignId, "canon.edit")
    const viewSelectId = useId()
    const searchInputId = useId()
    const partySelectId = useId()
    const includePublicId = useId()
    const lifecycleSelectId = useId()
    const publicationSelectId = useId()
    const publicationNoteId = useId()
    const publicOnly = view === "public"

    const hasParties = parties.length > 0
    // The public-only view never uses a party perspective, so a membership warning there would be
    // about nothing that view shows. The notice returns with any view that does use membership.
    const undetermined = !hasParties && partiesUndetermined && !publicOnly
    const undeterminedButUnused = !hasParties && partiesUndetermined && publicOnly

    return (
        <section aria-labelledby="knowledge-heading">
            <h1 id="knowledge-heading">Knowledge</h1>

            {canAuthor ? (
                <p className="authoring-page__actions-row">
                    <NewClaimLink campaignId={campaignId} />
                </p>
            ) : null}

            <div
                className="knowledge-page__filters"
                role="search"
                aria-label="Knowledge search"
            >
                <div className="knowledge-page__field">
                    <label htmlFor={viewSelectId}>
                        View
                    </label>
                    <select
                        id={viewSelectId}
                        value={view}
                        onChange={(event) =>
                            onViewChange(
                                event.currentTarget
                                    .value as KnowledgeView,
                            )
                        }
                    >
                        {viewOptions.map((option) => (
                            <option
                                key={option.value}
                                value={option.value}
                            >
                                {option.label}
                            </option>
                        ))}
                    </select>
                </div>

                {archiveBrowseAvailable && onLifecycleChange !== undefined ? (
                    <div className="knowledge-page__field">
                        <label htmlFor={lifecycleSelectId}>
                            Lifecycle
                        </label>
                        <select
                            id={lifecycleSelectId}
                            value={lifecycle}
                            onChange={(event) =>
                                onLifecycleChange(
                                    event.currentTarget
                                        .value as KnowledgeLifecycle,
                                )
                            }
                        >
                            {lifecycleOptions.map((option) => (
                                <option
                                    key={option.value}
                                    value={option.value}
                                >
                                    {option.label}
                                </option>
                            ))}
                        </select>
                    </div>
                ) : null}

                {publicationBrowseAvailable && onPublicationChange !== undefined ? (
                    <div className="knowledge-page__field">
                        <label htmlFor={publicationSelectId}>
                            Publication
                        </label>
                        {lifecycle === "active" ? (
                            <select
                                id={publicationSelectId}
                                value={publication ?? ""}
                                onChange={(event) => {
                                    const value = event.currentTarget.value
                                    onPublicationChange(
                                        value === "published" || value === "unpublished"
                                            ? value
                                            : null,
                                    )
                                }}
                            >
                                {publicationOptions.map((option) => (
                                    <option key={option.value} value={option.value}>
                                        {option.label}
                                    </option>
                                ))}
                            </select>
                        ) : (
                            <>
                                <select
                                    id={publicationSelectId}
                                    value=""
                                    disabled
                                    aria-describedby={publicationNoteId}
                                >
                                    <option value="">Published history only</option>
                                </select>
                                <p id={publicationNoteId}>
                                    Archived knowledge is published history. Archived drafts are in the{" "}
                                    <ArchivedDraftsLink campaignId={campaignId} />
                                    .
                                </p>
                            </>
                        )}
                    </div>
                ) : null}

                <div className="knowledge-page__field">
                    <label htmlFor={searchInputId}>
                        Search
                    </label>
                    <input
                        id={searchInputId}
                        type="search"
                        value={query}
                        onChange={(event) =>
                            onQueryChange(event.currentTarget.value)
                        }
                    />
                </div>

                <div className="knowledge-page__field">
                    <label htmlFor={partySelectId}>
                        Party
                    </label>
                    <select
                        id={partySelectId}
                        value={partyId ?? ""}
                        disabled={!hasParties}
                        onChange={(event) => {
                            const value = event.currentTarget.value

                            onPartyChange(
                                value === "" ? null : value,
                            )
                        }}
                    >
                        <option
                            value=""
                            disabled={!hasParties}
                        >
                            {hasParties
                                ? "All parties"
                                : undetermined
                                  ? "Party membership undetermined"
                                  : undeterminedButUnused
                                    ? "Not used in this view"
                                    : "No party available"}
                        </option>

                        {parties.map((party) => (
                            <option
                                key={party.party_id}
                                value={party.party_id}
                            >
                                {party.party_name}
                            </option>
                        ))}
                    </select>
                    {undetermined ? (
                        <MembershipClockUnsetNotice campaignId={campaignId} subject="Party membership" />
                    ) : null}
                </div>

                <div className="knowledge-page__field">
                    <label htmlFor={includePublicId}>
                        <input
                            id={includePublicId}
                            type="checkbox"
                            checked={includePublic || publicOnly}
                            disabled={publicOnly}
                            onChange={(event) =>
                                onIncludePublicChange(
                                    event.currentTarget.checked,
                                )
                            }
                        />{" "}
                        Include public knowledge
                    </label>
                </div>
            </div>

            <p role="status" aria-live="polite" className="knowledge-page__notice">
                {notice}
            </p>

            {children}
        </section>
    )
}
