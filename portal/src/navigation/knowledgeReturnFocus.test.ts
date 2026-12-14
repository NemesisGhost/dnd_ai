import { beforeEach, describe, expect, it } from "vitest"
import { forgetOpenedClaim, observeLocation, rememberOpenedClaim, takeOpenedClaim } from "./knowledgeReturnFocus"

const LIST = "/app/c1/knowledge"
const ADDRESS = `${LIST}?q=o&publication=published&cursor=a`
const CLAIM = "/app/c1/knowledge/k1"

beforeEach(forgetOpenedClaim)

describe("Knowledge return journey", () => {
    it("is restorable only after list -> that claim -> that list address, and only once", () => {
        rememberOpenedClaim("c1", ADDRESS, "k1")
        expect(takeOpenedClaim("c1", ADDRESS)).toBeNull() // never left
        rememberOpenedClaim("c1", ADDRESS, "k1")
        observeLocation(CLAIM, "?section=sources")
        observeLocation(CLAIM, "?section=claim")
        expect(takeOpenedClaim("c1", ADDRESS)).toBeNull() // still on the claim
        observeLocation(LIST, "?publication=published&cursor=a&q=o") // key order is not identity
        expect(takeOpenedClaim("c1", ADDRESS)).toBe("k1")
        expect(takeOpenedClaim("c1", ADDRESS)).toBeNull()
    })

    it.each([
        ["another route from the claim", "/app/c1/review", ""],
        ["another claim", "/app/c1/knowledge/k2", ""],
        ["the list with another filter", LIST, "?publication=unpublished"],
        ["the list with another page", LIST, "?q=o&publication=published&cursor=b"],
        ["another campaign", "/app/c2/knowledge", "?q=o&publication=published&cursor=a"],
    ])("ends the journey: %s", (_name, path, search) => {
        rememberOpenedClaim("c1", ADDRESS, "k1")
        observeLocation(CLAIM, "")
        observeLocation(path, search)
        observeLocation(LIST, "?q=o&publication=published&cursor=a")
        expect(takeOpenedClaim("c1", ADDRESS)).toBeNull()
    })

    it("ends when the card's navigation went anywhere but the claim", () => {
        rememberOpenedClaim("c1", ADDRESS, "k1")
        observeLocation(LIST, "?q=o&publication=published&cursor=b")
        observeLocation(CLAIM, "")
        observeLocation(LIST, "?q=o&publication=published&cursor=a")
        expect(takeOpenedClaim("c1", ADDRESS)).toBeNull()
    })

    it("ends when the returned list moves on before it settles (a recovery rewrote the address)", () => {
        rememberOpenedClaim("c1", ADDRESS, "k1")
        observeLocation(CLAIM, "")
        observeLocation(LIST, "?q=o&publication=published&cursor=a")
        observeLocation(LIST, "?q=o&publication=published")
        expect(takeOpenedClaim("c1", ADDRESS)).toBeNull()
    })

    it("returns to a list opened without its perspective, by the address the claim link filled in", () => {
        const search = "?character_id=ch1"
        for (const back of ["", search]) {
            // Back returns to the address as opened; the breadcrumb returns with the perspective.
            rememberOpenedClaim("c1", LIST, "k1", search)
            observeLocation(CLAIM, search)
            observeLocation(LIST, back)
            expect(takeOpenedClaim("c1", LIST + back)).toBe("k1")
        }
        rememberOpenedClaim("c1", LIST, "k1", search)
        observeLocation(CLAIM, search)
        observeLocation(LIST, "?character_id=ch2") // a different perspective is another list
        expect(takeOpenedClaim("c1", `${LIST}?character_id=ch2`)).toBeNull()
    })

    it("another campaign cannot take it", () => {
        rememberOpenedClaim("c1", ADDRESS, "k1")
        observeLocation(CLAIM, "")
        observeLocation(LIST, "?q=o&publication=published&cursor=a")
        expect(takeOpenedClaim("c2", ADDRESS)).toBeNull()
        expect(takeOpenedClaim("c1", ADDRESS)).toBeNull()
    })
})
