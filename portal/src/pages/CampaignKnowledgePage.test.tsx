import {
    act,
    fireEvent,
    render,
    screen,
} from "@testing-library/react"
import {
    Link,
    MemoryRouter,
    Route,
    Routes,
    useLocation,
    useNavigate,
} from "react-router"
import {
    afterEach,
    beforeEach,
    describe,
    expect,
    it,
    vi,
} from "vitest"
import {
    CharacterPerspectiveContext,
} from "../context/CharacterPerspectiveContext"
import {
    SessionContext,
    useSession,
} from "../context/SessionContext"
import {
    useKnowledgeItems,
} from "../hooks/useKnowledgeItems"
import type {
    SessionBootstrapState,
} from "../hooks/useSessionBootstrap"
import { knowledgePageFixture } from "../fixtures/knowledge"
import type { AuthorizedParty } from "../types/bootstrap"
import {
    CampaignKnowledgePage,
} from "./CampaignKnowledgePage"

vi.mock("../hooks/useKnowledgeItems", () => ({
    useKnowledgeItems: vi.fn(),
}))

vi.mock("../context/SessionContext", async (importOriginal) => {
    const actual = await importOriginal<typeof import("../context/SessionContext")>()
    return {
        ...actual,
        useSession: vi.fn(),
    }
})

const useKnowledgeItemsMock =
    vi.mocked(useKnowledgeItems)
const useSessionMock = vi.mocked(useSession)

const partyPrimary: AuthorizedParty = {
    party_id: "party-primary",
    party_name: "The Adventuring Party",
}

const partyCouncil: AuthorizedParty = {
    party_id: "party-council",
    party_name: "The Merchant Council",
}

function buildSessionState(
    charactersToParties: Record<string, AuthorizedParty[]>,
): SessionBootstrapState {
    return {
        status: "authenticated",
        bootstrap: {
            user: {
                user_id: "user-a",
                display_name: "Test User",
            },
            csrf_token: "fixture-csrf-token",
            browser_session_id: "browser-session-a",
            startup_campaign_id: "campaign-a",
            campaign_preferences: {
              startup_mode: "resume_last_visited",
              preferred_campaign_id: null,
              last_visited_campaign_id: null,
            },
            campaigns: [
                {
                    campaign_id: "campaign-a",
                    campaign_name: "Campaign A",
                    world_id: null,
                    world_name: null,
                    timeline_id: null,
                    timeline_name: null,
                    roles: [],
                    character_perspectives: Object.entries(
                        charactersToParties,
                    ).map(
                        ([characterId, authorizedParties]) => ({
                            character_id: characterId,
                            character_name: characterId,
                            authorized_parties: authorizedParties,
                        }),
                    ),
                    selected_character_id: null,
                    capabilities: [],
                },
                {
                    campaign_id: "campaign-b",
                    campaign_name: "Campaign B",
                    world_id: null,
                    world_name: null,
                    timeline_id: null,
                    timeline_name: null,
                    roles: [],
                    character_perspectives: [],
                    selected_character_id: null,
                    capabilities: [],
                },
            ],
            features: {
                ask: false,
                ai_summaries: false,
                gm_briefs: false,
                cited_rules: false,
            },
        },
    }
}

beforeEach(() => {
    vi.useFakeTimers()

    useKnowledgeItemsMock.mockReset()

    useKnowledgeItemsMock.mockReturnValue({
        state: {
            status: "success",
            page: knowledgePageFixture,
        },
        retry: vi.fn(),
    })

    useSessionMock.mockReset()

    useSessionMock.mockReturnValue({
        state: buildSessionState({
            "character-a": [partyPrimary, partyCouncil],
        }),
        reload: vi.fn(), refresh: vi.fn(),
    })
})

afterEach(() => {
    vi.useRealTimers()
})

function typeInSearch(value: string) {
    fireEvent.change(
        screen.getByRole("searchbox", {
            name: "Search",
        }),
        {
            target: {
                value,
            },
        },
    )

    act(() => {
        vi.advanceTimersByTime(180)
    })
}

function RouterProbe() {
    const location = useLocation()
    const navigate = useNavigate()

    return (
        <>
            <output data-testid="location">
                {location.pathname + location.search}
            </output>
            <button type="button" onClick={() => void navigate(-1)}>
                Probe back
            </button>
        </>
    )
}

function archiveBrowsePage(available: boolean) {
    return {
        ...knowledgePageFixture,
        archive_browse_available: available,
    }
}

function mockPage(page: unknown) {
    useKnowledgeItemsMock.mockReturnValue({
        state: { status: "success", page: page as never },
        retry: vi.fn(),
    })
}

function renderCampaignKnowledgePage(
    path = "/app/campaign-a/knowledge",
    characterId: string | null = "character-a",
) {
    const getSelectedCharacterId = vi.fn(
        () => characterId,
    )

    const view = render(
        <CharacterPerspectiveContext.Provider
            value={{
                getSelectedCharacterId,
                selectCharacter: vi.fn(),
            }}
        >
            <MemoryRouter initialEntries={[path]}>
                <RouterProbe />
                <Routes>
                    <Route
                        path="/app/:campaignId/knowledge"
                        element={<CampaignKnowledgePage />}
                    />
                    <Route
                        path="/knowledge"
                        element={<CampaignKnowledgePage />}
                    />
                </Routes>
            </MemoryRouter>
        </CharacterPerspectiveContext.Provider>,
    )

    return { ...view, getSelectedCharacterId }
}

describe("CampaignKnowledgePage", () => {
    it("requests the initial Knowledge page for the route campaign and perspective", () => {
        renderCampaignKnowledgePage()

        expect(
            useKnowledgeItemsMock,
        ).toHaveBeenCalledWith(
            "campaign-a",
            "known",
            "character-a",
            null,
            "",
            null,
            null,
            true,
            "active",
            null,
        )

        expect(
            screen.getByRole("heading", {
                name: "Knowledge",
                level: 1,
            }),
        ).toBeInTheDocument()

        expect(
            screen.getByText(
                knowledgePageFixture.items[0].statement,
            ),
        ).toBeInTheDocument()
    })

    it("passes the selected character's authorized parties to the party selector", () => {
        renderCampaignKnowledgePage()

        const partySelect = screen.getByRole(
            "combobox",
            { name: "Party" },
        )

        expect(partySelect).toBeEnabled()

        expect(
            screen
                .getAllByRole("option")
                .filter((option) =>
                    partySelect.contains(option),
                )
                .map((option) => option.textContent),
        ).toEqual([
            "All parties",
            "The Adventuring Party",
            "The Merchant Council",
        ])
    })

    it("applies filters and resets pagination", () => {
        renderCampaignKnowledgePage()

        fireEvent.click(
            screen.getByRole("button", {
                name: "Next page",
            }),
        )

        expect(
            useKnowledgeItemsMock,
        ).toHaveBeenLastCalledWith(
            "campaign-a",
            "known",
            "character-a",
            null,
            "",
            null,
            "next-knowledge-page",
            true,
            "active",
            null,
        )

        fireEvent.change(
            screen.getByRole("combobox", {
                name: "View",
            }),
            {
                target: {
                    value: "rumors",
                },
            },
        )

        expect(
            useKnowledgeItemsMock,
        ).toHaveBeenLastCalledWith(
            "campaign-a",
            "rumors",
            "character-a",
            null,
            "",
            null,
            null,
            true,
            "active",
            null,
        )

        typeInSearch("ossuary")

        expect(
            useKnowledgeItemsMock,
        ).toHaveBeenLastCalledWith(
            "campaign-a",
            "rumors",
            "character-a",
            null,
            "ossuary",
            null,
            null,
            true,
            "active",
            null,
        )

        fireEvent.click(
            screen.getByRole("button", {
                name: "Next page",
            }),
        )

        fireEvent.change(
            screen.getByRole("combobox", {
                name: "Party",
            }),
            {
                target: {
                    value: "party-council",
                },
            },
        )

        expect(
            useKnowledgeItemsMock,
        ).toHaveBeenLastCalledWith(
            "campaign-a",
            "rumors",
            "character-a",
            "party-council",
            "ossuary",
            null,
            null,
            true,
            "active",
            null,
        )
    })


    it("keeps showing previous results while a search refreshes", () => {
        renderCampaignKnowledgePage()

        expect(
            screen.getByText(
                knowledgePageFixture.items[0]
                    .statement,
            ),
        ).toBeInTheDocument()

        useKnowledgeItemsMock.mockReturnValue({
            state: {
                status: "refreshing",
                page: knowledgePageFixture,
            },
            retry: vi.fn(),
        })

        typeInSearch("ossuary")

        const resultsRegion = screen.getByRole(
            "region",
            {
                name: "Knowledge results",
            },
        )

        expect(resultsRegion).toHaveAttribute(
            "aria-busy",
            "true",
        )

        expect(
            screen.getByText(
                knowledgePageFixture.items[0]
                    .statement,
            ),
        ).toBeInTheDocument()

        expect(
            screen.queryByText("Updating results…"),
        ).not.toBeInTheDocument()

        act(() => {
            vi.advanceTimersByTime(200)
        })

        expect(
            screen.getByText("Updating results…"),
        ).toBeInTheDocument()
    })


    it("keeps a single page heading while the results region is loading", () => {
        useKnowledgeItemsMock.mockReturnValue({
            state: {
                status: "loading",
            },
            retry: vi.fn(),
        })

        renderCampaignKnowledgePage()

        expect(
            screen.getAllByRole("heading", {
                level: 1,
            }),
        ).toHaveLength(1)

        expect(
            screen.getByRole("heading", {
                name: "Knowledge",
                level: 1,
            }),
        ).toBeInTheDocument()

        expect(
            screen.getByRole("heading", {
                name: "Loading knowledge",
                level: 2,
            }),
        ).toBeInTheDocument()
    })

    it("keeps a single page heading while the results region shows an error", () => {
        useKnowledgeItemsMock.mockReturnValue({
            state: {
                status: "error",
                error: new Error("boom"),
            },
            retry: vi.fn(),
        })

        renderCampaignKnowledgePage()

        expect(
            screen.getAllByRole("heading", {
                level: 1,
            }),
        ).toHaveLength(1)

        expect(
            screen.getByRole("heading", {
                name: "Knowledge",
                level: 1,
            }),
        ).toBeInTheDocument()

        expect(
            screen.getByRole("heading", {
                name: "Knowledge information unavailable",
                level: 2,
            }),
        ).toBeInTheDocument()
    })

    it("does not reload on every keystroke while typing a search", () => {
        renderCampaignKnowledgePage()

        const searchInput =
            screen.getByRole("searchbox", {
                name: "Search",
            })

        fireEvent.change(searchInput, {
            target: {
                value: "o",
            },
        })

        act(() => {
            vi.advanceTimersByTime(100)
        })

        fireEvent.change(searchInput, {
            target: {
                value: "os",
            },
        })

        act(() => {
            vi.advanceTimersByTime(100)
        })

        fireEvent.change(searchInput, {
            target: {
                value: "oss",
            },
        })

        expect(
            useKnowledgeItemsMock,
        ).toHaveBeenLastCalledWith(
            "campaign-a",
            "known",
            "character-a",
            null,
            "",
            null,
            null,
            true,
            "active",
            null,
        )

        act(() => {
            vi.advanceTimersByTime(300)
        })

        expect(
            useKnowledgeItemsMock,
        ).toHaveBeenLastCalledWith(
            "campaign-a",
            "known",
            "character-a",
            null,
            "oss",
            null,
            null,
            true,
            "active",
            null,
        )
    })

    it("resets pagination and the party filter when the selected character perspective changes", () => {
        useSessionMock.mockReturnValue({
            state: buildSessionState({
                "character-a": [partyPrimary],
                "character-b": [partyCouncil],
            }),
            reload: vi.fn(), refresh: vi.fn(),
        })

        const getSelectedCharacterId = vi.fn(
            () => "character-a",
        )

        function renderWithPerspective() {
            return render(
                <CharacterPerspectiveContext.Provider
                    value={{
                        getSelectedCharacterId,
                        selectCharacter: vi.fn(),
                    }}
                >
                    <MemoryRouter
                        initialEntries={[
                            "/app/campaign-a/knowledge",
                        ]}
                    >
                        <Routes>
                            <Route
                                path="/app/:campaignId/knowledge"
                                element={
                                    <CampaignKnowledgePage />
                                }
                            />
                        </Routes>
                    </MemoryRouter>
                </CharacterPerspectiveContext.Provider>,
            )
        }

        const { rerender } = renderWithPerspective()

        fireEvent.change(
            screen.getByRole("combobox", {
                name: "Party",
            }),
            {
                target: {
                    value: "party-primary",
                },
            },
        )

        fireEvent.click(
            screen.getByRole("button", {
                name: "Next page",
            }),
        )

        expect(
            useKnowledgeItemsMock,
        ).toHaveBeenLastCalledWith(
            "campaign-a",
            "known",
            "character-a",
            "party-primary",
            "",
            null,
            "next-knowledge-page",
            true,
            "active",
            null,
        )

        getSelectedCharacterId.mockReturnValue(
            "character-b",
        )

        rerender(
            <CharacterPerspectiveContext.Provider
                value={{
                    getSelectedCharacterId,
                    selectCharacter: vi.fn(),
                }}
            >
                <MemoryRouter
                    initialEntries={[
                        "/app/campaign-a/knowledge",
                    ]}
                >
                    <Routes>
                        <Route
                            path="/app/:campaignId/knowledge"
                            element={
                                <CampaignKnowledgePage />
                            }
                        />
                    </Routes>
                </MemoryRouter>
            </CharacterPerspectiveContext.Provider>,
        )

        expect(
            useKnowledgeItemsMock,
        ).toHaveBeenLastCalledWith(
            "campaign-a",
            "known",
            "character-b",
            null,
            "",
            null,
            null,
            true,
            "active",
            null,
        )

        expect(
            screen.getByRole("combobox", {
                name: "Party",
            }),
        ).toHaveValue("")
    })

    it("resets filters and pagination when the campaign changes", () => {
        render(
            <CharacterPerspectiveContext.Provider
                value={{
                    getSelectedCharacterId: vi.fn(
                        () => "character-a",
                    ),
                    selectCharacter: vi.fn(),
                }}
            >
                <MemoryRouter
                    initialEntries={[
                        "/app/campaign-a/knowledge",
                    ]}
                >
                    <Routes>
                        <Route
                            path="/app/:campaignId/knowledge"
                            element={
                                <>
                                    <CampaignKnowledgePage />
                                    <Link to="/app/campaign-b/knowledge">
                                        Switch campaign
                                    </Link>
                                </>
                            }
                        />
                    </Routes>
                </MemoryRouter>
            </CharacterPerspectiveContext.Provider>,
        )

        fireEvent.change(
            screen.getByRole("combobox", {
                name: "View",
            }),
            {
                target: {
                    value: "rumors",
                },
            },
        )

        typeInSearch("ossuary")

        fireEvent.click(
            screen.getByRole("button", {
                name: "Next page",
            }),
        )

        expect(
            useKnowledgeItemsMock,
        ).toHaveBeenLastCalledWith(
            "campaign-a",
            "rumors",
            "character-a",
            null,
            "ossuary",
            null,
            "next-knowledge-page",
            true,
            "active",
            null,
        )

        fireEvent.click(
            screen.getByRole("link", {
                name: "Switch campaign",
            }),
        )

        expect(
            useKnowledgeItemsMock,
        ).toHaveBeenLastCalledWith(
            "campaign-b",
            "known",
            "character-a",
            null,
            "",
            null,
            null,
            true,
            "active",
            null,
        )

        expect(
            screen.getByRole("searchbox", {
                name: "Search",
            }),
        ).toHaveValue("")

        expect(
            screen.getByRole("combobox", {
                name: "View",
            }),
        ).toHaveValue("known")
    })

    it("carries the selected character perspective into each Knowledge card's detail link", () => {
        renderCampaignKnowledgePage()

        expect(
            screen.getByRole("link", {
                name: knowledgePageFixture.items[0].statement,
            }),
        ).toHaveAttribute(
            "href",
            "/app/campaign-a/knowledge/knowledge-glass-ossuary?character_id=character-a",
        )
    })

    it("updates each Knowledge card's link when the character perspective changes", () => {
        useSessionMock.mockReturnValue({
            state: buildSessionState({
                "character-a": [partyPrimary],
                "character-b": [partyCouncil],
            }),
            reload: vi.fn(), refresh: vi.fn(),
        })

        const getSelectedCharacterId = vi.fn(
            () => "character-a",
        )

        function renderWithPerspective() {
            return render(
                <CharacterPerspectiveContext.Provider
                    value={{
                        getSelectedCharacterId,
                        selectCharacter: vi.fn(),
                    }}
                >
                    <MemoryRouter
                        initialEntries={[
                            "/app/campaign-a/knowledge",
                        ]}
                    >
                        <Routes>
                            <Route
                                path="/app/:campaignId/knowledge"
                                element={
                                    <CampaignKnowledgePage />
                                }
                            />
                        </Routes>
                    </MemoryRouter>
                </CharacterPerspectiveContext.Provider>,
            )
        }

        const { rerender } = renderWithPerspective()

        expect(
            screen.getByRole("link", {
                name: knowledgePageFixture.items[0].statement,
            }),
        ).toHaveAttribute(
            "href",
            "/app/campaign-a/knowledge/knowledge-glass-ossuary?character_id=character-a",
        )

        getSelectedCharacterId.mockReturnValue(
            "character-b",
        )

        rerender(
            <CharacterPerspectiveContext.Provider
                value={{
                    getSelectedCharacterId,
                    selectCharacter: vi.fn(),
                }}
            >
                <MemoryRouter
                    initialEntries={[
                        "/app/campaign-a/knowledge",
                    ]}
                >
                    <Routes>
                        <Route
                            path="/app/:campaignId/knowledge"
                            element={
                                <CampaignKnowledgePage />
                            }
                        />
                    </Routes>
                </MemoryRouter>
            </CharacterPerspectiveContext.Provider>,
        )

        expect(
            screen.getByRole("link", {
                name: knowledgePageFixture.items[0].statement,
            }),
        ).toHaveAttribute(
            "href",
            "/app/campaign-a/knowledge/knowledge-glass-ossuary?character_id=character-b",
        )
    })

    it("does not request Knowledge data without a campaign ID", () => {
        render(
            <CharacterPerspectiveContext.Provider
                value={{
                    getSelectedCharacterId: vi.fn(
                        () => "character-a",
                    ),
                    selectCharacter: vi.fn(),
                }}
            >
                <MemoryRouter
                    initialEntries={["/knowledge"]}
                >
                    <Routes>
                        <Route
                            path="/knowledge"
                            element={<CampaignKnowledgePage />}
                        />
                    </Routes>
                </MemoryRouter>
            </CharacterPerspectiveContext.Provider>,
        )

        expect(
            screen.getByRole("heading", {
                name: "Knowledge unavailable",
            }),
        ).toBeInTheDocument()

        expect(
            useKnowledgeItemsMock,
        ).not.toHaveBeenCalled()
    })

    it("includes public knowledge by default and only drops it on an explicit opt-out", () => {
        renderCampaignKnowledgePage()

        fireEvent.click(
            screen.getByRole("button", {
                name: "Next page",
            }),
        )

        fireEvent.click(
            screen.getByRole("checkbox", {
                name: "Include public knowledge",
            }),
        )

        expect(
            useKnowledgeItemsMock,
        ).toHaveBeenLastCalledWith(
            "campaign-a",
            "known",
            "character-a",
            null,
            "",
            null,
            null,
            false,
            "active",
            null,
        )

        // Selecting a party adds that audience; it never re-enables or
        // removes public knowledge on its own.
        fireEvent.change(
            screen.getByRole("combobox", {
                name: "Party",
            }),
            {
                target: {
                    value: "party-primary",
                },
            },
        )

        expect(
            useKnowledgeItemsMock,
        ).toHaveBeenLastCalledWith(
            "campaign-a",
            "known",
            "character-a",
            "party-primary",
            "",
            null,
            null,
            false,
            "active",
            null,
        )

        // The public-only view ignores the opt-out.
        fireEvent.change(
            screen.getByRole("combobox", {
                name: "View",
            }),
            {
                target: {
                    value: "public",
                },
            },
        )

        expect(
            useKnowledgeItemsMock,
        ).toHaveBeenLastCalledWith(
            "campaign-a",
            "public",
            "character-a",
            "party-primary",
            "",
            null,
            null,
            true,
            "active",
            null,
        )
    })
    describe("archived knowledge browsing", () => {
        it("offers no Lifecycle filter unless the server says archive browsing is available", () => {
            mockPage(knowledgePageFixture)
            renderCampaignKnowledgePage()

            expect(
                screen.queryByRole("combobox", { name: "Lifecycle" }),
            ).not.toBeInTheDocument()
        })

        it("offers Active / Archived / All when the server allows it", () => {
            mockPage(archiveBrowsePage(true))
            renderCampaignKnowledgePage()

            const lifecycle = screen.getByRole("combobox", {
                name: "Lifecycle",
            })
            expect(lifecycle).toHaveValue("active")
            expect(
                Array.from(
                    (lifecycle as HTMLSelectElement).options,
                ).map((option) => option.label),
            ).toEqual(["Active", "Archived", "All"])
        })

        it("keeps the lifecycle in the address, resets the cursor, and requests it", () => {
            mockPage(archiveBrowsePage(true))
            renderCampaignKnowledgePage()

            fireEvent.click(
                screen.getByRole("button", { name: "Next page" }),
            )
            expect(useKnowledgeItemsMock).toHaveBeenLastCalledWith(
                "campaign-a",
                "known",
                "character-a",
                null,
                "",
                null,
                "next-knowledge-page",
                true,
                "active",
                null,
            )

            fireEvent.change(
                screen.getByRole("combobox", { name: "Lifecycle" }),
                { target: { value: "archived" } },
            )

            expect(useKnowledgeItemsMock).toHaveBeenLastCalledWith(
                "campaign-a",
                "known",
                "character-a",
                null,
                "",
                null,
                null,
                true,
                "archived",
                null,
            )
            expect(screen.getByTestId("location")).toHaveTextContent(
                "/app/campaign-a/knowledge?lifecycle=archived",
            )

            fireEvent.change(
                screen.getByRole("combobox", { name: "Lifecycle" }),
                { target: { value: "active" } },
            )
            expect(screen.getByTestId("location").textContent).toBe(
                "/app/campaign-a/knowledge",
            )
        })

        it("restores lifecycle, view, search and party from the address", () => {
            mockPage(archiveBrowsePage(true))
            renderCampaignKnowledgePage(
                "/app/campaign-a/knowledge?lifecycle=all&view=rumors&q=ossuary&party_id=party-primary",
            )

            expect(useKnowledgeItemsMock).toHaveBeenLastCalledWith(
                "campaign-a",
                "rumors",
                "character-a",
                "party-primary",
                "ossuary",
                null,
                null,
                true,
                "all",
                null,
            )
            expect(
                screen.getByRole("searchbox", { name: "Search" }),
            ).toHaveValue("ossuary")
            expect(
                screen.getByRole("combobox", { name: "View" }),
            ).toHaveValue("rumors")
        })

        it("treats an unknown lifecycle or view in the address as the default", () => {
            mockPage(knowledgePageFixture)
            renderCampaignKnowledgePage(
                "/app/campaign-a/knowledge?lifecycle=everything&view=bogus",
            )

            expect(useKnowledgeItemsMock).toHaveBeenLastCalledWith(
                "campaign-a",
                "known",
                "character-a",
                null,
                "",
                null,
                null,
                true,
                "active",
                null,
            )
        })

        it("brings the previous lifecycle, view and search back with Back", () => {
            mockPage(archiveBrowsePage(true))
            renderCampaignKnowledgePage()

            fireEvent.change(
                screen.getByRole("combobox", { name: "View" }),
                { target: { value: "rumors" } },
            )
            fireEvent.change(
                screen.getByRole("combobox", { name: "Lifecycle" }),
                { target: { value: "archived" } },
            )
            typeInSearch("shard")

            expect(screen.getByTestId("location").textContent).toBe(
                "/app/campaign-a/knowledge?view=rumors&q=shard&lifecycle=archived",
            )

            // Typing replaces; the lifecycle change was the last entry that was pushed.
            fireEvent.click(
                screen.getByRole("button", { name: "Probe back" }),
            )
            expect(screen.getByTestId("location").textContent).toBe(
                "/app/campaign-a/knowledge?view=rumors",
            )
            expect(
                screen.getByRole("searchbox", { name: "Search" }),
            ).toHaveValue("")
            expect(useKnowledgeItemsMock).toHaveBeenLastCalledWith(
                "campaign-a",
                "rumors",
                "character-a",
                null,
                "",
                null,
                null,
                true,
                "active",
                null,
            )
        })

        it("falls back to the active list when the server refuses the lifecycle", () => {
            useKnowledgeItemsMock.mockReturnValue({
                state: { status: "lifecycle_rejected" },
                retry: vi.fn(),
            })
            renderCampaignKnowledgePage(
                "/app/campaign-a/knowledge?lifecycle=archived&view=rumors",
            )

            expect(screen.getByTestId("location").textContent).toBe(
                "/app/campaign-a/knowledge?view=rumors",
            )
        })
    })
})

describe("CampaignKnowledgePage party selector without an effective clock", () => {
    const NOTICE = /Party membership cannot be determined because the campaign time has not been set/

    function useCampaignA(
        parties: Record<string, AuthorizedParty[]>,
        own: Record<string, unknown> = {},
        others: Record<string, unknown> = {},
    ) {
        const state = buildSessionState(parties)
        if (state.status !== "authenticated") throw new Error("fixture")
        const [a, b] = state.bootstrap.campaigns
        state.bootstrap.campaigns = [{ ...a!, ...own }, { ...b!, ...others }]
        const value = { state, reload: vi.fn(), refresh: vi.fn() }
        useSessionMock.mockReturnValue(value)
        return value
    }

    function partyOptions() {
        const select = screen.getByRole("combobox", { name: "Party" })
        return screen
            .getAllByRole("option")
            .filter((option) => select.contains(option))
            .map((option) => option.textContent)
    }

    it("says membership is undetermined instead of 'No party available'", () => {
        useCampaignA({ "character-a": [] }, { current_time_set: false })
        renderCampaignKnowledgePage()

        expect(screen.getByRole("combobox", { name: "Party" })).toBeDisabled()
        expect(partyOptions()).toEqual(["Party membership undetermined"])
        expect(screen.getByText(NOTICE)).toBeInTheDocument()
        // Independent behavior is untouched: the view, public toggle and results remain.
        expect(screen.getByRole("checkbox", { name: /public/i })).toBeEnabled()
        expect(screen.getByText(knowledgePageFixture.items[0].statement)).toBeInTheDocument()
    })

    it("offers Campaign Home only with canon.edit", () => {
        const value = useCampaignA({ "character-a": [] }, { current_time_set: false })
        const { unmount } = renderCampaignKnowledgePage()
        expect(screen.queryByRole("link", { name: /Set the campaign time/ })).toBeNull()
        unmount()

        const editor = useCampaignA({ "character-a": [] }, { current_time_set: false, capabilities: ["canon.edit"] })
        void value
        render(
            <SessionContext.Provider value={editor}>
                <CharacterPerspectiveContext.Provider
                    value={{ getSelectedCharacterId: () => "character-a", selectCharacter: vi.fn() }}
                >
                    <MemoryRouter initialEntries={["/app/campaign-a/knowledge"]}>
                        <Routes>
                            <Route path="/app/:campaignId/knowledge" element={<CampaignKnowledgePage />} />
                        </Routes>
                    </MemoryRouter>
                </CharacterPerspectiveContext.Provider>
            </SessionContext.Provider>,
        )
        expect(screen.getByRole("link", { name: /Set the campaign time/ })).toHaveAttribute(
            "href",
            "/app/campaign-a",
        )
    })

    it("keeps 'No party available' for a genuinely empty list when the clock is set", () => {
        useCampaignA({ "character-a": [] }, { current_time_set: true })
        renderCampaignKnowledgePage()
        expect(partyOptions()).toEqual(["No party available"])
        expect(screen.queryByText(NOTICE)).toBeNull()
    })

    it("treats a missing current_time_set as unknown, not as a missing clock", () => {
        useCampaignA({ "character-a": [] })
        renderCampaignKnowledgePage()
        expect(partyOptions()).toEqual(["No party available"])
        expect(screen.queryByText(NOTICE)).toBeNull()
    })

    it("lists authorized parties as usual when the clock is set", () => {
        useCampaignA({ "character-a": [partyPrimary, partyCouncil] }, { current_time_set: true })
        renderCampaignKnowledgePage()
        expect(partyOptions()).toEqual(["All parties", "The Adventuring Party", "The Merchant Council"])
        expect(screen.queryByText(NOTICE)).toBeNull()
    })

    it("reads the route campaign's own entry, not another campaign's", () => {
        useCampaignA({ "character-a": [] }, { current_time_set: true }, { current_time_set: false })
        renderCampaignKnowledgePage()
        expect(partyOptions()).toEqual(["No party available"])
        expect(screen.queryByText(NOTICE)).toBeNull()
    })

    it("has no party perspective to be undetermined without a selected character", () => {
        useCampaignA({ "character-a": [] }, { current_time_set: false })
        renderCampaignKnowledgePage("/app/campaign-a/knowledge", null)
        expect(partyOptions()).toEqual(["No party available"])
        expect(screen.queryByText(NOTICE)).toBeNull()
    })
})
