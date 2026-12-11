import {
    afterEach,
    describe,
    expect,
    it,
    vi,
} from "vitest"
import type { KnowledgeDetail, KnowledgePage } from "../types/knowledge"
import {
    fetchKnowledgeDetail,
    fetchKnowledgeItems,
    KnowledgeRequestError,
} from "./knowledge"

const knowledgePageFixture = {
    items: [
        {
            knowledge_item_id: "knowledge-a",
            knowledge_type_code: "fact",
            statement:
                "The Glass Ossuary lies beneath the Rootspire.",
            truth_status_code: null,
            sensitivity: null,
            awareness_level: "known",
            confidence: 95,
            willing_to_share: true,
            scope: "party",
            discovery_world_time_id: "world-time-a",
            source_event_id: "event-a",
            source_interaction_id: null,
            subject_entity_id: "location-a",
        },
        {
            knowledge_item_id: "knowledge-b",
            knowledge_type_code: "rumor",
            statement:
                "The Drowned Shard may open the western vault.",
            truth_status_code: null,
            sensitivity: null,
            awareness_level: "rumor",
            confidence: 40,
            willing_to_share: null,
            scope: "party",
            discovery_world_time_id: null,
            source_event_id: null,
            source_interaction_id: null,
            subject_entity_id: null,
        },
    ],
    next_cursor: "next-knowledge-page",
} satisfies KnowledgePage

afterEach(() => {
    vi.unstubAllGlobals()
})

describe("fetchKnowledgeItems", () => {
    it("returns an authorized page and safely encodes every parameter", async () => {
        const controller = new AbortController()

        const fetchMock = vi.fn().mockResolvedValue(
            new Response(
                JSON.stringify(knowledgePageFixture),
                {
                    status: 200,
                    headers: {
                        "Content-Type": "application/json",
                    },
                },
            ),
        )

        vi.stubGlobal("fetch", fetchMock)

        await expect(
            fetchKnowledgeItems(
                "campaign/a b",
                {
                    view: "party_shared",
                    characterId: "character/a b",
                    partyId: "party/a b",
                    query: "glass forge",
                    knowledgeType: "ancient rumor",
                    cursor: "opaque+/=",
                    limit: 50,
                },
                controller.signal,
            ),
        ).resolves.toEqual(knowledgePageFixture)

        expect(fetchMock).toHaveBeenCalledTimes(1)

        expect(fetchMock).toHaveBeenCalledWith(
            "/api/campaigns/campaign%2Fa%20b/knowledge?view=party_shared&character_id=character%2Fa+b&party_id=party%2Fa+b&q=glass+forge&type=ancient+rumor&cursor=opaque%2B%2F%3D&limit=50",
            {
                method: "GET",
                headers: {
                    Accept: "application/json",
                },
                cache: "no-store",
                signal: controller.signal,
            },
        )
    })

    it("sends include_public only for an explicit opt-out", async () => {
        const emptyPage = {
            items: [],
            next_cursor: null,
        } satisfies KnowledgePage

        const fetchMock = vi.fn().mockImplementation(
            () =>
                Promise.resolve(
                    new Response(JSON.stringify(emptyPage), {
                        status: 200,
                        headers: {
                            "Content-Type": "application/json",
                        },
                    }),
                ),
        )

        vi.stubGlobal("fetch", fetchMock)

        const base = {
            view: "known" as const,
            characterId: null,
            partyId: null,
            query: "",
            knowledgeType: null,
        }

        await fetchKnowledgeItems("campaign-a", { ...base, includePublic: true })
        await fetchKnowledgeItems("campaign-a", { ...base, includePublic: false })

        expect(fetchMock.mock.calls.map((call) => call[0])).toEqual([
            "/api/campaigns/campaign-a/knowledge?view=known",
            "/api/campaigns/campaign-a/knowledge?view=known&include_public=false",
        ])
    })

    it("sends lifecycle only when it is not active", async () => {
        const emptyPage = { items: [], next_cursor: null } satisfies KnowledgePage
        const fetchMock = vi.fn().mockImplementation(() =>
            Promise.resolve(
                new Response(JSON.stringify(emptyPage), {
                    status: 200,
                    headers: { "Content-Type": "application/json" },
                }),
            ),
        )
        vi.stubGlobal("fetch", fetchMock)

        const base = {
            view: "known" as const,
            characterId: null,
            partyId: null,
            query: "",
            knowledgeType: null,
        }

        await fetchKnowledgeItems("campaign-a", { ...base, lifecycle: "active" })
        await fetchKnowledgeItems("campaign-a", { ...base, lifecycle: "archived" })
        await fetchKnowledgeItems("campaign-a", { ...base, lifecycle: "all", cursor: "c" })

        expect(fetchMock.mock.calls.map((call) => call[0])).toEqual([
            "/api/campaigns/campaign-a/knowledge?view=known",
            "/api/campaigns/campaign-a/knowledge?view=known&lifecycle=archived",
            "/api/campaigns/campaign-a/knowledge?view=known&lifecycle=all&cursor=c",
        ])
    })

    it("omits empty optional parameters while preserving the required view", async () => {
        const emptyPage = {
            items: [],
            next_cursor: null,
        } satisfies KnowledgePage

        const fetchMock = vi.fn().mockResolvedValue(
            new Response(JSON.stringify(emptyPage), {
                status: 200,
                headers: {
                    "Content-Type": "application/json",
                },
            }),
        )

        vi.stubGlobal("fetch", fetchMock)

        await expect(
            fetchKnowledgeItems("campaign-a", {
                view: "known",
                characterId: null,
                partyId: null,
                query: "",
                knowledgeType: null,
            }),
        ).resolves.toEqual(emptyPage)

        expect(fetchMock).toHaveBeenCalledWith(
            "/api/campaigns/campaign-a/knowledge?view=known",
            {
                method: "GET",
                headers: {
                    Accept: "application/json",
                },
                cache: "no-store",
                signal: undefined,
            },
        )
    })

    it("sends the selected character on its own, never requiring a party", async () => {
        const fetchMock = vi.fn().mockResolvedValue(
            new Response(JSON.stringify({ items: [], next_cursor: null }), {
                status: 200,
                headers: { "Content-Type": "application/json" },
            }),
        )

        vi.stubGlobal("fetch", fetchMock)

        await fetchKnowledgeItems("campaign-a", {
            view: "known",
            characterId: "character-a",
            partyId: null,
            query: "",
            knowledgeType: null,
        })

        expect(fetchMock.mock.calls[0][0]).toBe(
            "/api/campaigns/campaign-a/knowledge?view=known&character_id=character-a",
        )
    })

    it("passes an opaque cursor without interpreting it", async () => {
        const fetchMock = vi.fn().mockResolvedValue(
            new Response(
                JSON.stringify({
                    items: [],
                    next_cursor: null,
                }),
                {
                    status: 200,
                    headers: {
                        "Content-Type": "application/json",
                    },
                },
            ),
        )

        vi.stubGlobal("fetch", fetchMock)

        await fetchKnowledgeItems("campaign-a", {
            view: "recent",
            characterId: "character-a",
            partyId: null,
            query: "",
            knowledgeType: null,
            cursor: "eyJvcGFxdWUiOiJjdXJzb3IifQ",
        })

        expect(fetchMock).toHaveBeenCalledWith(
            "/api/campaigns/campaign-a/knowledge?view=recent&character_id=character-a&cursor=eyJvcGFxdWUiOiJjdXJzb3IifQ",
            expect.objectContaining({
                method: "GET",
                cache: "no-store",
            }),
        )
    })

    it("sends publication only when one is chosen, before the cursor", async () => {
        const emptyPage = { items: [], next_cursor: null } satisfies KnowledgePage
        const fetchMock = vi.fn().mockImplementation(() =>
            Promise.resolve(new Response(JSON.stringify(emptyPage), { status: 200 })),
        )
        vi.stubGlobal("fetch", fetchMock)
        const base = { view: "known" as const, characterId: null, partyId: null, query: "", knowledgeType: null }

        await fetchKnowledgeItems("campaign-a", { ...base, publication: null })
        await fetchKnowledgeItems("campaign-a", { ...base, publication: "published" })
        await fetchKnowledgeItems("campaign-a", { ...base, publication: "unpublished", cursor: "c" })

        expect(fetchMock.mock.calls.map((call) => call[0])).toEqual([
            "/api/campaigns/campaign-a/knowledge?view=known",
            "/api/campaigns/campaign-a/knowledge?view=known&publication=published",
            "/api/campaigns/campaign-a/knowledge?view=known&publication=unpublished&cursor=c",
        ])
    })

    it.each([
        [403, "publication_browse_forbidden"],
        [400, "cursor_filter_mismatch"],
        [422, "invalid_cursor"],
        [422, "publication_lifecycle_conflict"],
    ])("carries the refusal code of a %s response (%s) and never the message", async (status, code) => {
        vi.stubGlobal(
            "fetch",
            vi.fn().mockResolvedValue(
                new Response(JSON.stringify({ error: { code, message: "words", correlation_id: "c" } }), { status }),
            ),
        )

        await expect(
            fetchKnowledgeItems("campaign-a", {
                view: "known",
                characterId: null,
                partyId: null,
                query: "",
                knowledgeType: null,
            }),
        ).rejects.toMatchObject({ status, code })
    })

    it("has no code when the body is empty, not JSON or not shaped like an error", async () => {
        for (const body of [null, "<html>", JSON.stringify({ error: "x" }), JSON.stringify({ error: { code: 7 } })]) {
            vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(body, { status: 500 })))
            await expect(
                fetchKnowledgeItems("campaign-a", {
                    view: "known",
                    characterId: null,
                    partyId: null,
                    query: "",
                    knowledgeType: null,
                }),
            ).rejects.toMatchObject({ status: 500, code: null })
        }
    })

    it("throws a typed error for an unsuccessful response", async () => {
        const fetchMock = vi.fn().mockResolvedValue(
            new Response(null, {
                status: 403,
            }),
        )

        vi.stubGlobal("fetch", fetchMock)

        const request = fetchKnowledgeItems(
            "campaign-a",
            {
                view: "character_private",
                characterId: "character-a",
                partyId: null,
                query: "",
                knowledgeType: null,
            },
        )

        await expect(request).rejects.toMatchObject({
            name: "KnowledgeRequestError",
            status: 403,
            message:
                "Knowledge request failed with status 403",
        })

        await expect(request).rejects.toBeInstanceOf(
            KnowledgeRequestError,
        )
    })
})

describe("fetchKnowledgeDetail", () => {
    const itemFixture: KnowledgeDetail = {
        knowledge_item_id: "knowledge-a",
        knowledge_type_code: "fact",
        statement: "The Glass Ossuary lies beneath the Rootspire.",
        truth_status_code: null,
        sensitivity: null,
        awareness_level: "understood",
        confidence: 85,
        willing_to_share: true,
    }

    afterEach(() => {
        vi.unstubAllGlobals()
    })

    it("requests the detail route with no perspective parameters when none are given", async () => {
        const fetchMock = vi.fn().mockResolvedValue(
            new Response(JSON.stringify(itemFixture), {
                status: 200,
                headers: { "Content-Type": "application/json" },
            }),
        )

        vi.stubGlobal("fetch", fetchMock)

        await expect(
            fetchKnowledgeDetail("campaign-a", "knowledge-a", null, null),
        ).resolves.toEqual(itemFixture)

        expect(fetchMock).toHaveBeenCalledWith(
            "/api/campaigns/campaign-a/knowledge/knowledge-a",
            {
                method: "GET",
                headers: { Accept: "application/json" },
                cache: "no-store",
                signal: undefined,
            },
        )
    })

    it("encodes the character and party perspective as query parameters", async () => {
        const fetchMock = vi.fn().mockResolvedValue(
            new Response(JSON.stringify(itemFixture), {
                status: 200,
                headers: { "Content-Type": "application/json" },
            }),
        )

        vi.stubGlobal("fetch", fetchMock)

        await fetchKnowledgeDetail(
            "campaign/a b",
            "knowledge:c d",
            "character-a",
            "party-a",
        )

        expect(fetchMock).toHaveBeenCalledWith(
            "/api/campaigns/campaign%2Fa%20b/knowledge/knowledge%3Ac%20d" +
                "?character_id=character-a&party_id=party-a",
            expect.objectContaining({ method: "GET" }),
        )
    })

    it("throws a typed error for an unsuccessful response, matching missing and unauthorized alike", async () => {
        vi.stubGlobal(
            "fetch",
            vi.fn().mockResolvedValue(new Response(null, { status: 404 })),
        )

        await expect(
            fetchKnowledgeDetail("campaign-a", "missing-item", null, null),
        ).rejects.toBeInstanceOf(KnowledgeRequestError)
    })
})