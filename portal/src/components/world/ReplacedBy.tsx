import { Link } from "react-router"
import type { SupersededBy } from "../../types/world"
import { worldRecordPath } from "./worldPaths"

interface Props {
    campaignId: string
    category: "location" | "organization" | "religion"
    // Named by the server only when this reader may open the replacement (F-C22-036, decision D-9).
    replacement: SupersededBy | null | undefined
    linkState?: object
}

// A replaced record's way on to the record that replaced it, always of the same kind.
export function ReplacedBy({ campaignId, category, replacement, linkState }: Props) {
    if (replacement === null || replacement === undefined) return null
    return (
        <p>
            Replaced by{" "}
            <Link to={worldRecordPath(campaignId, category, replacement.entity_id)} state={linkState}>
                {replacement.name}
            </Link>
            .
        </p>
    )
}
