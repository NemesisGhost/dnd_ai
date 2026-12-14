// Which claim a person opened from the Knowledge list, so the list they return to can put focus back
// on it. It is bound to one journey: list -> that claim -> back to that same list address. Held in
// memory only (a reload starts clean; nothing is persisted or sent anywhere) and read once.
//
// The journey is followed by watching every location change (KnowledgeReturnJourneyObserver, mounted in
// the authenticated shell):
//   list      the card was followed; the next location must be that claim.
//   claim     on the claim (its own sections and query stay on it); the next location that is not the
//             claim must be the same list address, or the journey is abandoned.
//   returned  back on the list (Back or the breadcrumb): the one state in which focus may be restored.
// Any other move, in any stage, ends the journey: another route, another campaign, another claim, a
// changed filter or page, a recovery that rewrote the address. Nothing expires on a timer.

type Stage = "list" | "claim" | "returned"

interface Journey {
    campaignId: string
    // The list's own address (path and query) when the claim was opened, and the same address with the
    // perspective the claim link filled in: the claim page's breadcrumb and list link return to that one.
    addresses: string[]
    claimId: string
    stage: Stage
}

let journey: Journey | null = null

// The same list address however its keys were ordered (a return rebuilds the query from the recorded
// filters plus the perspective). Repeated keys keep their order: the cursor trail is a sequence.
function canonicalAddress(address: string): string {
    const at = address.indexOf("?")
    if (at < 0) return address
    const entries = [...new URLSearchParams(address.slice(at + 1))]
    const keys = [...new Set(entries.map(([key]) => key))].sort()
    const ordered = keys.flatMap((key) => entries.filter(([name]) => name === key))
    return `${address.slice(0, at)}?${new URLSearchParams(ordered).toString()}`
}

function decoded(path: string): string {
    try {
        return decodeURIComponent(path)
    } catch {
        return path
    }
}

// The list address with any perspective the claim link carries and the list's own address lacks: a
// default perspective is in the card links without being in the address the list was opened at.
function withClaimPerspective(address: string, claimSearch: string): string {
    const [path, query] = address.split("?", 2)
    const params = new URLSearchParams(query)
    const claim = new URLSearchParams(claimSearch)
    for (const key of ["character_id", "party_id"]) {
        const value = claim.get(key)
        if (value !== null && !params.has(key)) params.set(key, value)
    }
    const search = params.toString()
    return search === "" ? path! : `${path}?${search}`
}

export function rememberOpenedClaim(campaignId: string, address: string, claimId: string, claimSearch = ""): void {
    const addresses = [address, withClaimPerspective(address, claimSearch)].map(canonicalAddress)
    journey = { campaignId, addresses, claimId, stage: "list" }
}

/** Called for every location the router settles on. Advances the journey or ends it. */
export function observeLocation(pathname: string, search: string): void {
    if (journey === null) return
    const here = decoded(pathname)
    const claimPath = decoded(`/app/${encodeURIComponent(journey.campaignId)}/knowledge/${encodeURIComponent(journey.claimId)}`)
    const listPath = decoded(`/app/${encodeURIComponent(journey.campaignId)}/knowledge`)
    const onJourneyList = here === listPath && journey.addresses.includes(canonicalAddress(pathname + search))

    switch (journey.stage) {
        case "list":
            if (here === claimPath) journey.stage = "claim"
            else if (!onJourneyList) journey = null
            return
        case "claim":
            if (here === claimPath) return
            if (onJourneyList) journey.stage = "returned"
            else journey = null
            return
        case "returned":
            if (!onJourneyList) journey = null
            return
    }
}

/**
 * The claim whose journey has just come back to exactly this list address, once. Outside that return
 * (a first visit, a reload, a list that was never left, any other address) nothing is remembered to act
 * on and nothing moves.
 */
export function takeOpenedClaim(campaignId: string, address: string): string | null {
    const current = journey
    if (current === null || current.stage !== "returned") return null
    journey = null
    if (current.campaignId !== campaignId || !current.addresses.includes(canonicalAddress(address))) return null
    return current.claimId
}

/** For tests and for the shell going away: forget anything remembered. */
export function forgetOpenedClaim(): void {
    journey = null
}
