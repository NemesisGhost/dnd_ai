import {
    act,
    fireEvent,
    render,
    screen,
    waitFor,
    within,
} from "@testing-library/react"
import {
    Link,
    Outlet,
    RouterProvider,
    createMemoryRouter,
} from "react-router"
import {
    afterEach,
    describe,
    expect,
    it,
    vi,
} from "vitest"
import { SessionContext } from "../context/SessionContext"
import { sessionBootstrapFixture } from "../fixtures/sessionBootstrap"
import { CampaignInvitationsPage } from "./CampaignInvitationsPage"

const CAMPAIGN_ID = sessionBootstrapFixture.campaigns[0].campaign_id
const OTHER_CAMPAIGN_ID = "other-campaign"

function jsonResponse(body: unknown, status = 200): Response {
    return new Response(JSON.stringify(body), {
        status,
        headers: { "Content-Type": "application/json" },
    })
}

function requestUrl(input: RequestInfo | URL): string {
    return typeof input === "string" ? input : input.toString()
}

// A data router, as the portal has: the page's departure guard needs one.
function renderPage(fetchMock: ReturnType<typeof vi.fn>, withSwitch: boolean) {
    vi.stubGlobal("fetch", fetchMock)
    const router = createMemoryRouter(
        [
            {
                element: (
                    <>
                        {withSwitch ? (
                            <Link to={`/app/${OTHER_CAMPAIGN_ID}/access/invitations`}>Switch campaign</Link>
                        ) : null}
                        <Outlet />
                    </>
                ),
                children: [
                    { path: "/app/:campaignId/access/invitations", element: <CampaignInvitationsPage /> },
                    { path: "/elsewhere", element: <p>Elsewhere page</p> },
                ],
            },
        ],
        { initialEntries: [`/app/${CAMPAIGN_ID}/access/invitations`] },
    )
    const rendered = render(
        <SessionContext.Provider
            value={{
                state: {
                    status: "authenticated",
                    bootstrap: sessionBootstrapFixture,
                },
                reload: vi.fn(), refresh: vi.fn().mockResolvedValue(undefined),
            }}
        >
            <RouterProvider router={router} />
        </SessionContext.Provider>,
    )
    return { ...rendered, router }
}

const renderAtCampaign = (fetchMock: ReturnType<typeof vi.fn>) => renderPage(fetchMock, false)
const renderAcrossCampaigns = (fetchMock: ReturnType<typeof vi.fn>) => renderPage(fetchMock, true)

afterEach(() => {
    vi.unstubAllGlobals()
})

describe("CampaignInvitationsPage invitations integration", () => {
    it("loads pending invitations, issues one new token, keeps it visible through the refetch, and never renders raw ids as text", async () => {
        const clipboardWriteText = vi.fn().mockResolvedValue(undefined)
        vi.stubGlobal("navigator", { clipboard: { writeText: clipboardWriteText } })

        let invitationsCallCount = 0
        const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
            const url = requestUrl(input)
            const method = init?.method ?? "GET"

            if (method === "GET" && url.includes("/invitations")) {
                invitationsCallCount += 1
                if (invitationsCallCount === 1) {
                    return Promise.resolve(
                        jsonResponse({
                            invitations: [
                                {
                                    campaign_invitation_id: "11111111-1111-1111-1111-111111111111",
                                    invited_email: null,
                                    invited_by_display_name: "Aria the GM",
                                    created_at: "2026-01-01T00:00:00Z",
                                    expires_at: "2026-01-08T00:00:00Z",
                                },
                            ],
                        }),
                    )
                }
                return Promise.resolve(
                    jsonResponse({
                        invitations: [
                            {
                                campaign_invitation_id: "22222222-2222-2222-2222-222222222222",
                                invited_email: "player@example.com",
                                invited_by_display_name: "Aria the GM",
                                created_at: "2026-01-02T00:00:00Z",
                                expires_at: "2026-01-09T00:00:00Z",
                            },
                        ],
                    }),
                )
            }

            if (method === "POST" && url.endsWith(`/campaigns/${CAMPAIGN_ID}/invitations`)) {
                return Promise.resolve(
                    jsonResponse(
                        {
                            campaign_invitation_id: "new-invitation-id",
                            token: "one-time-token",
                        },
                        201,
                    ),
                )
            }

            return Promise.reject(new Error(`unexpected fetch: ${method} ${url}`))
        })

        const { container } = renderAtCampaign(fetchMock)

        expect(await screen.findByRole("heading", { level: 1, name: "Invitations" })).toBeInTheDocument()
        expect(await screen.findByText("No email label")).toBeInTheDocument()
        expect(container.textContent).not.toContain("11111111-1111-1111-1111-111111111111")

        fireEvent.change(screen.getByLabelText("Optional email label"), {
            target: { value: "player@example.com" },
        })
        fireEvent.click(screen.getByRole("button", { name: "Issue invitation" }))

        expect(await screen.findByDisplayValue("one-time-token")).toBeInTheDocument()
        expect(await screen.findByText("This token is shown once and cannot be recovered later.")).toBeInTheDocument()
        expect(await screen.findByText("player@example.com")).toBeInTheDocument()

        fireEvent.click(screen.getByRole("button", { name: "Copy token" }))
        await waitFor(() => {
            expect(clipboardWriteText).toHaveBeenCalledWith("one-time-token")
        })
        expect(screen.getByText("Token copied.")).toBeInTheDocument()
    })

    it("clears an issued token synchronously when routing from campaign A to campaign B", async () => {
        const clipboardWriteText = vi.fn().mockResolvedValue(undefined)
        vi.stubGlobal("navigator", { clipboard: { writeText: clipboardWriteText } })

        const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
            const url = requestUrl(input)
            const method = init?.method ?? "GET"

            if (method === "GET" && url.endsWith(`/campaigns/${CAMPAIGN_ID}/invitations`)) {
                return Promise.resolve(jsonResponse({ invitations: [] }))
            }

            if (method === "GET" && url.endsWith(`/campaigns/${OTHER_CAMPAIGN_ID}/invitations`)) {
                return Promise.resolve(
                    jsonResponse({
                        invitations: [
                            {
                                campaign_invitation_id: "33333333-3333-3333-3333-333333333333",
                                invited_email: "other@example.com",
                                invited_by_display_name: "Aria the GM",
                                created_at: "2026-01-03T00:00:00Z",
                                expires_at: "2026-01-10T00:00:00Z",
                            },
                        ],
                    }),
                )
            }

            if (method === "POST" && url.endsWith(`/campaigns/${CAMPAIGN_ID}/invitations`)) {
                return Promise.resolve(
                    jsonResponse(
                        {
                            campaign_invitation_id: "a-issued-id",
                            token: "campaign-a-token",
                        },
                        201,
                    ),
                )
            }

            return Promise.reject(new Error(`unexpected fetch: ${method} ${url}`))
        })

        renderAcrossCampaigns(fetchMock)

        expect(await screen.findByRole("heading", { level: 1, name: "Invitations" })).toBeInTheDocument()

        fireEvent.click(screen.getByRole("button", { name: "Issue invitation" }))
        expect(await screen.findByDisplayValue("campaign-a-token")).toBeInTheDocument()

        await act(async () => {
            fireEvent.click(screen.getByRole("link", { name: "Switch campaign" }))
        })
        // The token is on screen, so the switch asks first (F-C22-003).
        const held = await screen.findByRole("dialog", { name: "Leave without the invitation token?" })
        await act(async () => {
            fireEvent.click(within(held).getByRole("button", { name: "Leave" }))
        })

        expect(await screen.findByText("other@example.com")).toBeInTheDocument()
        expect(screen.queryByDisplayValue("campaign-a-token")).not.toBeInTheDocument()
        expect(screen.queryByRole("button", { name: "Copy token" })).not.toBeInTheDocument()

        fireEvent.click(screen.getByRole("button", { name: "Issue invitation" }))
        expect(clipboardWriteText).not.toHaveBeenCalled()
    })

    it("shows explicit lost-response guidance for an idempotent replay with no token", async () => {
        const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
            const url = requestUrl(input)
            const method = init?.method ?? "GET"

            if (method === "GET" && url.includes("/invitations")) {
                return Promise.resolve(
                    jsonResponse({
                        invitations: [
                            {
                                campaign_invitation_id: "44444444-4444-4444-4444-444444444444",
                                invited_email: "player@example.com",
                                invited_by_display_name: "Aria the GM",
                                created_at: "2026-01-04T00:00:00Z",
                                expires_at: "2026-01-11T00:00:00Z",
                            },
                        ],
                    }),
                )
            }

            if (method === "POST" && url.endsWith(`/campaigns/${CAMPAIGN_ID}/invitations`)) {
                return Promise.resolve(
                    jsonResponse(
                        {
                            campaign_invitation_id: "44444444-4444-4444-4444-444444444444",
                            token: null,
                        },
                        201,
                    ),
                )
            }

            return Promise.reject(new Error(`unexpected fetch: ${method} ${url}`))
        })

        const { container } = renderAtCampaign(fetchMock)

        expect(await screen.findByRole("heading", { level: 1, name: "Invitations" })).toBeInTheDocument()

        fireEvent.change(screen.getByLabelText("Optional email label"), {
            target: { value: "player@example.com" },
        })
        fireEvent.click(screen.getByRole("button", { name: "Issue invitation" }))

        expect(
            await screen.findByText(/already issued, but the original token is unavailable/i),
        ).toBeInTheDocument()
        expect(
            screen.getByText(/revoke the pending invitation and issue a new one if the token was not received/i),
        ).toBeInTheDocument()
        expect(screen.queryByRole("heading", { name: "Copy invitation token now" })).not.toBeInTheDocument()
        expect(container.textContent).not.toContain("Invitation issued.")
    })

    it("clears an older issued token before showing replay guidance for a later issuance replay", async () => {
        const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
            const url = requestUrl(input)
            const method = init?.method ?? "GET"

            if (method === "GET" && url.includes("/invitations")) {
                return Promise.resolve(
                    jsonResponse({
                        invitations: [
                            {
                                campaign_invitation_id: "55555555-5555-5555-5555-555555555555",
                                invited_email: "player@example.com",
                                invited_by_display_name: "Aria the GM",
                                created_at: "2026-01-05T00:00:00Z",
                                expires_at: "2026-01-12T00:00:00Z",
                            },
                        ],
                    }),
                )
            }

            if (method === "POST" && url.endsWith(`/campaigns/${CAMPAIGN_ID}/invitations`)) {
                const body = String(init?.body ?? "")
                if (body.includes("first@example.com")) {
                    return Promise.resolve(
                        jsonResponse(
                            {
                                campaign_invitation_id: "first-issued-id",
                                token: "older-token",
                            },
                            201,
                        ),
                    )
                }
                return Promise.resolve(
                    jsonResponse(
                        {
                            campaign_invitation_id: "first-issued-id",
                            token: null,
                        },
                        201,
                    ),
                )
            }

            return Promise.reject(new Error(`unexpected fetch: ${method} ${url}`))
        })

        renderAtCampaign(fetchMock)

        expect(await screen.findByRole("heading", { level: 1, name: "Invitations" })).toBeInTheDocument()

        fireEvent.change(screen.getByLabelText("Optional email label"), {
            target: { value: "first@example.com" },
        })
        fireEvent.click(screen.getByRole("button", { name: "Issue invitation" }))

        expect(await screen.findByDisplayValue("older-token")).toBeInTheDocument()
        expect(screen.getByRole("button", { name: "Copy token" })).toBeInTheDocument()

        fireEvent.change(screen.getByLabelText("Optional email label"), {
            target: { value: "second@example.com" },
        })
        fireEvent.click(screen.getByRole("button", { name: "Issue invitation" }))

        expect(screen.queryByDisplayValue("older-token")).not.toBeInTheDocument()
        expect(screen.queryByRole("button", { name: "Copy token" })).not.toBeInTheDocument()
        expect(
            await screen.findByText(/already issued, but the original token is unavailable/i),
        ).toBeInTheDocument()
        expect(
            screen.getByText(/revoke the pending invitation and issue a new one if the token was not received/i),
        ).toBeInTheDocument()
    })

    // F-C22-003, decision D-4: the bounded safeguards around a lost issue response and a shown token.
    function issuing(post: () => Promise<Response>) {
        let reads = 0
        const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
            const url = requestUrl(input)
            if ((init?.method ?? "GET") === "POST") return post()
            if (url.includes("/invitations")) {
                reads += 1
                return Promise.resolve(jsonResponse({ invitations: [] }))
            }
            return Promise.reject(new Error(`unexpected fetch: ${url}`))
        })
        return { fetchMock, reads: () => reads }
    }

    async function issueAndLeave(router: ReturnType<typeof renderPage>["router"]) {
        fireEvent.click(await screen.findByRole("button", { name: "Issue invitation" }))
        await act(async () => {
            void router.navigate("/elsewhere")
        })
    }

    function unloadPrevented(): boolean {
        const event = new Event("beforeunload", { cancelable: true })
        act(() => {
            window.dispatchEvent(event)
        })
        return event.defaultPrevented
    }

    it.each([
        ["a lost connection", () => Promise.reject(new TypeError("Failed to fetch"))],
        ["a server failure", () => Promise.resolve(jsonResponse({}, 503))],
    ])("says after %s that it cannot tell whether the invitation was issued, and re-reads the list", async (_name, post) => {
        const server = issuing(post)
        renderAtCampaign(server.fetchMock)
        await screen.findByText("No outstanding invitations.")
        fireEvent.click(screen.getByRole("button", { name: "Issue invitation" }))
        expect(
            await screen.findByText(
                "The portal cannot tell whether this invitation was issued. Check the outstanding invitations below before issuing another.",
            ),
        ).toBeInTheDocument()
        expect(screen.queryByText(/could not be issued/)).toBeNull()
        await waitFor(() => expect(server.reads()).toBe(2))
    })

    it("asks before leaving an unconfirmed issue, also after the label is edited", async () => {
        const server = issuing(() => Promise.reject(new TypeError("Failed to fetch")))
        const { router } = renderAtCampaign(server.fetchMock)
        fireEvent.click(await screen.findByRole("button", { name: "Issue invitation" }))
        await screen.findByText(/cannot tell whether/)
        fireEvent.change(screen.getByLabelText("Optional email label"), { target: { value: "x@example.com" } })
        expect(unloadPrevented()).toBe(true)
        await act(async () => {
            void router.navigate("/elsewhere")
        })
        const dialog = await screen.findByRole("dialog", { name: "Leave without knowing whether the invitation was issued?" })
        fireEvent.click(within(dialog).getByRole("button", { name: "Stay" }))
        expect(router.state.location.pathname).toBe(`/app/${CAMPAIGN_ID}/access/invitations`)
    })

    it("asks before leaving while the invitation is being issued", async () => {
        const { router } = renderAtCampaign(issuing(() => new Promise<Response>(() => {})).fetchMock)
        await issueAndLeave(router)
        expect(
            await screen.findByRole("dialog", { name: "Leave while the invitation is being issued?" }),
        ).toHaveTextContent("It may still be issued, and its token will not be shown.")
        expect(unloadPrevented()).toBe(true)
    })

    it("asks before leaving a shown token, and not after it is dismissed", async () => {
        const server = issuing(() =>
            Promise.resolve(jsonResponse({ campaign_invitation_id: "i1", token: "shown-token" }, 201)),
        )
        const { router } = renderAtCampaign(server.fetchMock)
        fireEvent.click(await screen.findByRole("button", { name: "Issue invitation" }))
        await screen.findByDisplayValue("shown-token")
        await act(async () => {
            void router.navigate("/elsewhere")
        })
        const dialog = await screen.findByRole("dialog", { name: "Leave without the invitation token?" })
        expect(dialog).not.toHaveTextContent("shown-token")
        fireEvent.click(within(dialog).getByRole("button", { name: "Stay" }))
        fireEvent.click(screen.getByRole("button", { name: "Dismiss token" }))
        expect(unloadPrevented()).toBe(false)
        await act(async () => {
            void router.navigate("/elsewhere")
        })
        expect(await screen.findByText("Elsewhere page")).toBeInTheDocument()
    })

    it("asks nothing after a refused issue", async () => {
        const server = issuing(() => Promise.resolve(jsonResponse({}, 422)))
        const { router } = renderAtCampaign(server.fetchMock)
        fireEvent.click(await screen.findByRole("button", { name: "Issue invitation" }))
        await screen.findByText("The invitation could not be issued. Try again.")
        // The guard hears of the refusal in an effect after the text appears.
        await waitFor(() => expect(unloadPrevented()).toBe(false))
        await act(async () => {
            void router.navigate("/elsewhere")
        })
        expect(await screen.findByText("Elsewhere page")).toBeInTheDocument()
    })

    it("closes its question when a held issue is then refused", async () => {
        let answer: (response: Response) => void = () => {}
        const server = issuing(
            () =>
                new Promise<Response>((resolve) => {
                    answer = resolve
                }),
        )
        const { router } = renderAtCampaign(server.fetchMock)
        await issueAndLeave(router)
        await screen.findByRole("dialog", { name: "Leave while the invitation is being issued?" })
        await act(async () => {
            answer(jsonResponse({}, 422))
        })
        expect(await screen.findByText("The invitation could not be issued. Try again.")).toBeInTheDocument()
        expect(screen.queryByRole("dialog")).not.toBeInTheDocument()
        expect(screen.queryByText("Elsewhere page")).not.toBeInTheDocument()
    })
})
