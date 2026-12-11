// Which claim a person opened from the Knowledge list, so the list they return to can put focus back
// on it. Held in memory only, for the one list address they left: a reload starts clean, a link that
// was never followed leaves nothing behind, and nothing is persisted or sent anywhere. It is read once.

interface OpenedClaim {
    campaignId: string
    // The list's own address (path and query) when the claim was opened, perspective included.
    address: string
    claimId: string
}

let opened: OpenedClaim | null = null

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

export function rememberOpenedClaim(campaignId: string, address: string, claimId: string): void {
    opened = { campaignId, address: canonicalAddress(address), claimId }
}

/**
 * The claim opened from exactly this list address, once. Any other list address reading first (a
 * different filter or page, another campaign) discards the memory instead of acting on it, so focus
 * moves only on the return it was kept for.
 */
export function takeOpenedClaim(campaignId: string, address: string): string | null {
    const remembered = opened
    opened = null
    if (remembered === null || remembered.campaignId !== campaignId || remembered.address !== canonicalAddress(address)) {
        return null
    }
    return remembered.claimId
}

/** For tests: forget anything remembered. */
export function forgetOpenedClaim(): void {
    opened = null
}
