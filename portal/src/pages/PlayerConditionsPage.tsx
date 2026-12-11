import { Link, useParams } from "react-router"
import { SelfManageableConditionsPanel } from "../components/characters/SelfManageableConditionsPanel"
import { useCampaignCapability } from "../hooks/useCampaignCapability"
import { usePageArrival } from "../hooks/usePageArrival"
import "../components/authoring/authoring.css"

// /app/:campaignId/player-conditions — the campaign rule that says which conditions a player who controls a
// character may apply and remove (P15-C20-S02, F-S02-1). A campaign GM's page: offered only when the bootstrap lists
// `canon.edit`, reached from Game master tools on Campaign Home, and never gated by `access.manage` (membership and
// access administration are not involved). Every request is authorized again by the server.
export function PlayerConditionsPage() {
    const { campaignId } = useParams<{ campaignId: string }>()
    const id = campaignId ?? ""
    const canEdit = useCampaignCapability(campaignId, "canon.edit")
    const headingRef = usePageArrival(true)
    return (
        <div className="authoring-page">
            <p className="authoring-page__breadcrumb">
                <Link to={`/app/${encodeURIComponent(id)}/home`}>Campaign home</Link>
            </p>
            <h1 id="player-conditions-heading" ref={headingRef} tabIndex={-1}>
                Conditions players may manage
            </h1>
            {!canEdit ? (
                <p role="alert">You do not have permission to manage which conditions players may manage.</p>
            ) : (
                // Keyed by campaign: nothing read for one campaign is shown under another.
                <SelfManageableConditionsPanel key={id} campaignId={id} headingId="player-conditions-heading" />
            )}
        </div>
    )
}
