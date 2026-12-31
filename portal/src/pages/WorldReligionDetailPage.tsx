import { ReplacedBy } from "../components/world/ReplacedBy"
import { WorldRecordBack } from "../components/world/WorldRecordBack"
import { religionAuthoringPath } from "../api/organizationAuthoring"
import { AuthoringEditLink } from "../components/AuthoringEditLink"
import { DetailPanel } from "../components/DetailPanel"
import { usePageArrival } from "../hooks/usePageArrival"
import { FactGrid } from "../components/FactGrid"
import type { ReligionDetail } from "../types/world"

interface WorldReligionDetailPageProps {
    campaignId: string
    religion: ReligionDetail
}

// The reading panels of a religion. serving_organization_ids carries no authorized display
// label in the current contract — deliberately never rendered as a raw
// UUID; the section is omitted rather than shown empty or with an id
// (docs/reference/portal-style.md §10.2, §15 — see the Phase 13D backend contract
// limitation noted in this workstream's report). Shared by the reader and the editors' workspace.
export function ReligionPanels({ religion }: { religion: ReligionDetail }) {
    return (
        <div className="world-detail__panel-grid">
            <DetailPanel title="Overview">
                <FactGrid
                    items={[
                        {
                            key: "pantheon",
                            label: "Pantheon structure",
                            value: religion.pantheon_structure ?? "Not recorded",
                        },
                    ]}
                />
            </DetailPanel>
        </div>
    )
}

// Religion detail. The reader everyone sees; editors get the workspace instead, which reuses the
// panels.
export function WorldReligionDetailPage({
    campaignId,
    religion,
}: WorldReligionDetailPageProps) {
    const headingRef = usePageArrival(true)
    return (
        <section aria-labelledby="world-religion-heading">
            <WorldRecordBack campaignId={campaignId} current={religion.name} />

            <p className="world-detail__eyebrow">Religion</p>
            <h1 id="world-religion-heading" ref={headingRef} tabIndex={-1}>
                {religion.name}
            </h1>

            <AuthoringEditLink
                campaignId={campaignId}
                noun="religion"
                viewPath={religionAuthoringPath(campaignId, religion.religion_id)}
                editPath={`/app/${encodeURIComponent(campaignId)}/world/religion/${encodeURIComponent(religion.religion_id)}/edit`}
                detail={religion}
            />

            {religion.summary !== null && (
                <p className="world-detail__summary">{religion.summary}</p>
            )}

            <ReplacedBy campaignId={campaignId} category="religion" replacement={religion.superseded_by} />

            <ReligionPanels religion={religion} />
        </section>
    )
}
