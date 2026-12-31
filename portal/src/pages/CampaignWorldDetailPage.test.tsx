import { render, screen, waitFor, within } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router"
import { beforeEach, describe, expect, it, vi } from "vitest"
import type { CharacterDetail } from "../types/character"
import type { LocationDetail } from "../types/world"
import { CampaignWorldDetailPage } from "./CampaignWorldDetailPage"

const {
    fetchLocationDetailMock,
    fetchReligionDetailMock,
    fetchItemDetailMock,
    fetchEventDetailMock,
    fetchCharacterMock,
    fetchOrganizationDetailMock,
} = vi.hoisted(() => ({
    fetchLocationDetailMock: vi.fn(),
    fetchReligionDetailMock: vi.fn(),
    fetchItemDetailMock: vi.fn(),
    fetchEventDetailMock: vi.fn(),
    fetchCharacterMock: vi.fn(),
    fetchOrganizationDetailMock: vi.fn(),
}))

vi.mock("../api/world", async (importOriginal) => {
    const actual = await importOriginal<typeof import("../api/world")>()
    return {
        ...actual,
        fetchLocationDetail: fetchLocationDetailMock,
        fetchReligionDetail: fetchReligionDetailMock,
        fetchItemDetail: fetchItemDetailMock,
        fetchEventDetail: fetchEventDetailMock,
        fetchOrganizationDetail: fetchOrganizationDetailMock,
    }
})

vi.mock("../api/character", async (importOriginal) => {
    const actual = await importOriginal<typeof import("../api/character")>()
    return {
        ...actual,
        fetchCharacter: fetchCharacterMock,
    }
})

vi.mock("../context/SessionContext", async () => {
    const { createContext } = await import("react")
    return {
        SessionContext: createContext(null),
        useSession: () => ({ reload: vi.fn() }),
    }
})

const locationFixture: LocationDetail = {
    location_id: "location-a",
    name: "The Sunken Archive",
    summary: null,
    location_type_code: "building",
    parent_location_id: null,
    breadcrumbs: [],
    population: null,
    building_use: null,
    danger_level: null,
    is_searched: null,
    is_destroyed: null,
    alarm_level: null,
    condition_notes: null,
}

const characterFixture: CharacterDetail = {
    character_id: "character-a",
    name: "Sella Vane",
    character_kind: "character",
    species_code: "human",
    size_category: "medium",
    current_hit_points: null,
    maximum_hit_points: null,
    temporary_hit_points: null,
    exhaustion_level: null,
    death_save_successes: null,
    death_save_failures: null,
    current_location_id: null,
    active_encounter_id: null,
    conditions: null,
    resources: null,
}

function renderAt(path: string) {
    return render(
        <MemoryRouter initialEntries={[path]}>
            <Routes>
                <Route
                    path="/app/:campaignId/world/:category/:entityId"
                    element={<CampaignWorldDetailPage />}
                />
                <Route
                    path="/app/:campaignId/world/:category"
                    element={<CampaignWorldDetailPage />}
                />
            </Routes>
        </MemoryRouter>,
    )
}

beforeEach(() => {
    fetchLocationDetailMock.mockReset()
    fetchReligionDetailMock.mockReset()
    fetchItemDetailMock.mockReset()
    fetchEventDetailMock.mockReset()
    fetchCharacterMock.mockReset()
})

describe("CampaignWorldDetailPage", () => {
    it("loads and renders the location detail route", async () => {
        fetchLocationDetailMock.mockResolvedValue(locationFixture)

        renderAt("/app/campaign-a/world/location/location-a")

        await waitFor(() => {
            expect(
                screen.getByRole("heading", {
                    level: 1,
                    name: "The Sunken Archive",
                }),
            ).toBeInTheDocument()
        })

        expect(fetchLocationDetailMock).toHaveBeenCalledWith(
            "campaign-a",
            "location-a",
            expect.any(AbortSignal),
        )
    })

    it("loads the audience-safe character detail, never the full character sheet", async () => {
        fetchCharacterMock.mockResolvedValue(characterFixture)

        renderAt("/app/campaign-a/world/character/character-a")

        await waitFor(() => {
            expect(
                screen.getByRole("heading", { level: 1, name: "Sella Vane" }),
            ).toBeInTheDocument()
        })

        expect(fetchCharacterMock).toHaveBeenCalledWith(
            "campaign-a",
            "character-a",
            expect.any(AbortSignal),
        )

        // A direct entry to the World route: the breadcrumb is World, then the character.
        const trail = screen.getByRole("navigation", { name: "Breadcrumb" })
        expect(within(trail).getByRole("link", { name: "World" })).toHaveAttribute("href", "/app/campaign-a/world")
        expect(within(trail).getByText("Character")).toHaveAttribute("aria-current", "page")
    })

    it("fails closed for an unsupported category (relationship)", () => {
        renderAt("/app/campaign-a/world/relationship/rel-a")

        expect(
            screen.getByText("World detail unavailable"),
        ).toBeInTheDocument()

        expect(fetchLocationDetailMock).not.toHaveBeenCalled()
    })

    it("fails closed for an invalid category string", () => {
        renderAt("/app/campaign-a/world/quest/quest-a")

        expect(
            screen.getByText("World detail unavailable"),
        ).toBeInTheDocument()
    })

    it("fails closed when the entity id is missing", () => {
        renderAt("/app/campaign-a/world/location")

        expect(
            screen.getByText("World detail unavailable"),
        ).toBeInTheDocument()

        expect(fetchLocationDetailMock).not.toHaveBeenCalled()
    })
})

// F-C22-036 (decision D-9): a record reader links to the replacement the server names. The server names one
// only when this reader may open it, so a hidden replacement (null) or an absent field shows nothing.
describe("CampaignWorldDetailPage replacement link", () => {
    beforeEach(() => {
        vi.stubGlobal(
            "fetch",
            vi.fn(() => Promise.resolve(new Response(JSON.stringify({ items: [], next_cursor: null }), { status: 200 }))),
        )
    })

    const readers = [
        ["location", fetchLocationDetailMock, locationFixture],
        [
            "organization",
            fetchOrganizationDetailMock,
            {
                organization_id: "old",
                name: "Old Watch",
                summary: null,
                kind_code: "organization",
                organization_type_code: "organization",
                public_description: null,
                parent: null,
                headquarters: null,
                religion: null,
                status_code: null,
            },
        ],
        [
            "religion",
            fetchReligionDetailMock,
            {
                religion_id: "old",
                name: "Old Faith",
                summary: null,
                pantheon_structure: null,
                serving_organization_ids: [],
            },
        ],
    ] as const

    async function open(category: string, mock: typeof fetchLocationDetailMock, detail: object) {
        mock.mockResolvedValue(detail)
        renderAt(`/app/campaign-a/world/${category}/old`)
        await screen.findByRole("heading", { level: 1 })
    }

    it.each(readers)("links a superseded %s to its replacement", async (category, mock, fixture) => {
        await open(category, mock, {
            ...fixture,
            canon_status: "superseded",
            lifecycle_status: "active",
            superseded_by: { entity_id: "new record", name: "New Record" },
        })
        expect(screen.getByRole("link", { name: "New Record" })).toHaveAttribute(
            "href",
            `/app/campaign-a/world/${category}/new%20record`,
        )
        expect(screen.getByText(/Replaced by/)).toBeInTheDocument()
    })

    it.each(readers)("shows nothing for a %s whose replacement is hidden", async (category, mock, fixture) => {
        await open(category, mock, { ...fixture, canon_status: "superseded", superseded_by: null })
        expect(screen.queryByText(/Replaced by/)).not.toBeInTheDocument()
    })

    it.each(readers)("shows nothing for a %s with no replacement field", async (category, mock, fixture) => {
        await open(category, mock, fixture)
        expect(screen.queryByText(/Replaced by/)).not.toBeInTheDocument()
    })
})
