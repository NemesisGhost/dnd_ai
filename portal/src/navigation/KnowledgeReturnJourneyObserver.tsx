import { useEffect } from "react"
import { useLocation } from "react-router"
import { forgetOpenedClaim, observeLocation } from "./knowledgeReturnFocus"

// Follows the router so the Knowledge list's return focus belongs to the journey it was kept for.
// Renders nothing; leaving the shell (sign-out) ends any journey.
export function KnowledgeReturnJourneyObserver() {
    const { pathname, search, key } = useLocation()

    useEffect(() => {
        observeLocation(pathname, search)
    }, [pathname, search, key])

    useEffect(() => forgetOpenedClaim, [])

    return null
}
