// Shared by the controller sections that sit beside the hit-point controls (P15-C20-S02).

const WHOLE_NUMBER = /^\d+$/

// A whole number within [min, max] typed as text, or null (the server stays authoritative).
export function whole(text: string, min: number, max: number): number | null {
    const trimmed = text.trim()
    if (!WHOLE_NUMBER.test(trimmed)) return null
    const value = Number(trimmed)
    return Number.isSafeInteger(value) && value >= min && value <= max ? value : null
}

// A confirmed refusal that says what the page shows may be out of date: lost control (403, 404), a value the
// server's bounds refused, or a condition no longer designated. The section reads again before anything else is
// sent; the read never sends a write, and a failed one only holds further changes.
export function refusalNeedsRead(cause: unknown, codes: readonly string[]): boolean {
    const status = (cause as { status?: unknown }).status
    const code = (cause as { code?: unknown }).code
    return status === 403 || status === 404 || (typeof code === "string" && codes.includes(code))
}

export const CONTROL_LOST = "You no longer control this character here."
export const CLOCK_REQUIRED = "This campaign has no current time yet; ask your GM."
export const NOT_INITIALIZED = "This character has no starting state in this campaign yet; ask your GM."
