import { useLocation } from "react-router"
import type { KnowledgeListItem } from "../types/knowledge"
import { rememberOpenedClaim } from "../navigation/knowledgeReturnFocus"
import { humanizeCode } from "../utils/humanize"
import { useTaskLinkState } from "../navigation/useTaskLinkState"
import { EntityCard } from "./EntityCard"
import { KnowledgeSubjectLink } from "./KnowledgeSubjectLink"

interface KnowledgeCardProps {
    campaignId: string
    item: KnowledgeListItem
    /** The currently selected character perspective, carried into the
     * detail link's URL so a direct refresh/bookmark reproduces the same
     * authorized character-dependent view (docs/reference/portal-style.md §11.2). */
    characterId: string | null
    /** The currently selected party filter, carried into the detail link's
     * URL so a direct refresh/bookmark reproduces the same authorized
     * party-filtered view (docs/reference/portal-style.md §11.2). */
    partyId: string | null
    /** Opens the claim somewhere else (the Member preview keeps its own context in the address).
     * The subject link is then left out, because it would leave that context. */
    detailHref?: string
    /** The router state for the claim and subject links: the task with this list's own state, so a
     * return reopens the same filters and page. Defaults to the task the list is the page of. */
    linkState?: object
}

function buildDetailPath(
    campaignId: string,
    knowledgeItemId: string,
    characterId: string | null,
    partyId: string | null,
): string {
    const path =
        `/app/${encodeURIComponent(campaignId)}` +
        `/knowledge/${encodeURIComponent(knowledgeItemId)}`

    const searchParameters = new URLSearchParams()

    if (characterId !== null) {
        searchParameters.set("character_id", characterId)
    }

    if (partyId !== null) {
        searchParameters.set("party_id", partyId)
    }

    const query = searchParameters.toString()

    return query === "" ? path : `${path}?${query}`
}

// What an author-only status says about a never-published claim, in the reader's words.
const UNPUBLISHED_LABELS: Record<string, string> = {
    draft: "Draft",
    proposed: "In review",
    approved: "Approved",
    rejected: "Rejected",
}

// Badges: an archived claim, one the world has replaced or retired, and (only where the server sent the
// authoring state, which it does for `canon.edit` holders alone) a claim that has never been published.
// Everyday published, active claims stay unbadged. The status is the claim's own record state, never
// a verdict on whether the claim is true.
function historyStatusLabel(item: KnowledgeListItem): string | null {
    const labels: string[] = []

    if (item.canon_status != null && UNPUBLISHED_LABELS[item.canon_status] !== undefined) {
        labels.push(UNPUBLISHED_LABELS[item.canon_status]!)
    }

    if (item.lifecycle_status === "archived") {
        labels.push("Archived")
    }

    if (
        item.canon_status === "superseded" ||
        item.canon_status === "deprecated"
    ) {
        labels.push(humanizeCode(item.canon_status))
    }

    return labels.length === 0 ? null : labels.join(" · ")
}

// Domain-specific wrapper mapping one authorized KnowledgeListItem into the
// shared EntityCard primitive. The claim text is the card's content and its
// one link; the claim kind is a quiet secondary label. Scope and canonical
// truth are not repeated here: they live on the claim page, and truth is
// never inferred from scope, sensitivity, confidence, or a null value
// (docs/reference/portal-behavior.md §5.6). The labelled "About" area sits below the card's own
// link and appears only for the server's authorized subject summary, so
// opening the claim and opening its subject are separate actions.
export function KnowledgeCard({
    campaignId,
    item,
    characterId,
    partyId,
    detailHref,
    linkState,
}: KnowledgeCardProps) {
    // A claim (or its subject) opened from a list is a step of the task the list is the page of.
    const ownTaskState = useTaskLinkState()
    const taskState = linkState ?? ownTaskState
    const location = useLocation()
    const status = historyStatusLabel(item)
    const claimPath = buildDetailPath(campaignId, item.knowledge_item_id, characterId, partyId)
    const metadata: string[] = [humanizeCode(item.knowledge_type_code)]

    if (item.awareness_level !== null) {
        metadata.push(`Awareness: ${humanizeCode(item.awareness_level)}`)
    }

    if (item.confidence !== null) {
        metadata.push(`Confidence: ${item.confidence}%`)
    }

    if (item.willing_to_share !== null) {
        metadata.push(
            item.willing_to_share
                ? "Willing to share"
                : "Not willing to share",
        )
    }

    return (
        <EntityCard
            className="knowledge-card"
            status={status}
            title={item.statement}
            metadata={metadata}
            to={detailHref ?? claimPath}
            linkLabel={status === null ? item.statement : `${item.statement}, ${status}`}
            linkState={taskState}
            onLinkClick={
                detailHref === undefined
                    ? () =>
                          rememberOpenedClaim(
                              campaignId,
                              location.pathname + location.search,
                              item.knowledge_item_id,
                              claimPath.split("?")[1] ?? "",
                          )
                    : undefined
            }
            footer={
                detailHref !== undefined ||
                item.subject === null ||
                item.subject === undefined ? undefined : (
                    <KnowledgeSubjectLink
                        campaignId={campaignId}
                        subject={item.subject}
                        characterId={characterId}
                        partyId={partyId}
                        variant="card"
                        linkState={taskState}
                    />
                )
            }
        />
    )
}
