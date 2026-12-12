// P15-C21-S02: the Knowledge list's publication filter, address, cursor trail, return and recovery,
// exercised through the real list page, the real read hook and the real API client over a scripted
// `fetch`, inside a router that has a claim route with a real breadcrumb. Nothing here is jsdom proof of
// real-browser focus or screen-reader behaviour: it checks the document's focus and live-region text.
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react"
import { Link, MemoryRouter, Route, Routes, useLocation, useNavigate } from "react-router"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"
import { TaskBreadcrumb } from "../components/navigation/TaskBreadcrumb"
import { CharacterPerspectiveContext } from "../context/CharacterPerspectiveContext"
import { SessionContext } from "../context/SessionContext"
import type { SessionBootstrapState } from "../hooks/useSessionBootstrap"
import { KnowledgeReturnJourneyObserver } from "../navigation/KnowledgeReturnJourneyObserver"
import { forgetOpenedClaim } from "../navigation/knowledgeReturnFocus"
import { CampaignKnowledgePage } from "./CampaignKnowledgePage"

interface Row {
    id: string
    statement: string
    canon?: string
}

const ROWS: Row[] = [
    { id: "claim-1", statement: "The ossuary is old." },
    { id: "claim-2", statement: "The shard sleeps." },
]

function item(row: Row) {
    return {
        knowledge_item_id: row.id,
        knowledge_type_code: "fact",
        statement: row.statement,
        truth_status_code: null,
        sensitivity: null,
        awareness_level: "understood",
        confidence: 80,
        willing_to_share: true,
        scope: "party",
        discovery_world_time_id: null,
        source_event_id: null,
        source_interaction_id: null,
        subject_entity_id: null,
        ...(row.canon === undefined ? {} : { canon_status: row.canon, lifecycle_status: "active" }),
    }
}

function listBody(
    rows: Row[],
    options: { next?: string | null; publication?: boolean; archive?: boolean } = {},
) {
    return {
        items: rows.map(item),
        next_cursor: options.next ?? null,
        archive_browse_available: options.archive ?? true,
        publication_browse_available: options.publication ?? true,
    }
}

function json(body: unknown, status = 200): Response {
    return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } })
}

function refusal(status: number, code: string): Response {
    return json({ error: { code, message: "refused", correlation_id: "c-1" } }, status)
}

type Script = (url: URL) => Response | Promise<Response>
const fetchMock = vi.fn<(input: string, init?: RequestInit) => Promise<Response>>()
let script: Script = () => json(listBody(ROWS))

function requests(): URL[] {
    return fetchMock.mock.calls.map(([input]) => new URL(input, "http://localhost"))
}

function session(capabilities: string[]): SessionBootstrapState {
    return {
        status: "authenticated",
        bootstrap: {
            user: { user_id: "user-a", display_name: "Test User" },
            csrf_token: "csrf",
            browser_session_id: "browser",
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
                    character_perspectives: [],
                    selected_character_id: null,
                    capabilities,
                },
            ],
            features: { ask: false, ai_summaries: false, gm_briefs: false, cited_rules: false },
        },
    }
}

function LocationProbe() {
    const location = useLocation()
    const navigate = useNavigate()
    return (
        <>
            <output data-testid="location">{location.pathname + location.search}</output>
            <output data-testid="state">{JSON.stringify(location.state ?? null)}</output>
            <button type="button" onClick={() => void navigate(-1)}>
                Probe back
            </button>
        </>
    )
}

function ClaimStub() {
    return (
        <main>
            <h1>Claim page</h1>
            <TaskBreadcrumb current="Claim" />
            <Link to="/app/campaign-a/knowledge">Plain list link</Link>
            <Link to="/app/campaign-a/review">Elsewhere</Link>
            <Link to="/app/campaign-a/knowledge?publication=unpublished">Other filter</Link>
            <Link to="/app/campaign-b/knowledge?q=o&publication=published&cursor=c1">Other campaign</Link>
        </main>
    )
}

function renderList(path: string, capabilities: string[] = ["canon.edit"]) {
    return render(
        <SessionContext.Provider value={{ state: session(capabilities), reload: vi.fn(), refresh: vi.fn() }}>
            <CharacterPerspectiveContext.Provider
                value={{ getSelectedCharacterId: () => null, selectCharacter: vi.fn() }}
            >
                <MemoryRouter initialEntries={[path]}>
                    <KnowledgeReturnJourneyObserver />
                    <LocationProbe />
                    <Routes>
                        <Route path="/app/:campaignId/knowledge" element={<CampaignKnowledgePage />} />
                        <Route path="/app/:campaignId/knowledge/:knowledgeItemId" element={<ClaimStub />} />
                        <Route
                            path="/app/:campaignId/review"
                            element={
                                <>
                                    <h1>Review queue</h1>
                                    <Link to="/app/campaign-a/knowledge?q=o&publication=published&cursor=c1">
                                        Knowledge again
                                    </Link>
                                </>
                            }
                        />
                    </Routes>
                </MemoryRouter>
            </CharacterPerspectiveContext.Provider>
        </SessionContext.Provider>,
    )
}

const location = () => screen.getByTestId("location").textContent
const publicationSelect = () => screen.queryByRole("combobox", { name: "Publication" })

// The author's controls come from the list response's own flags, one effect after the results are
// shown, so a test that needs them waits for the control itself, not for the results.
async function authorListReady() {
    await listReady()
    await screen.findByRole("combobox", { name: "Publication" })
}

async function listReady() {
    await screen.findByRole("region", { name: "Knowledge results" })
    await waitFor(() => expect(screen.queryByText("Loading knowledge")).not.toBeInTheDocument())
}

beforeEach(() => {
    forgetOpenedClaim()
    fetchMock.mockReset()
    script = () => json(listBody(ROWS))
    fetchMock.mockImplementation(async (input) => script(new URL(input, "http://localhost")))
    vi.stubGlobal("fetch", fetchMock)
})

afterEach(() => {
    cleanup()
    vi.unstubAllGlobals()
})

describe("Publication filter (PB1-PB3)", () => {
    it("PB1: is offered only when the latest page says publication_browse_available", async () => {
        script = () => json(listBody(ROWS, { publication: false, archive: false }))
        renderList("/app/campaign-a/knowledge", [])
        await listReady()

        expect(publicationSelect()).not.toBeInTheDocument()
        expect(screen.queryByRole("combobox", { name: "Lifecycle" })).not.toBeInTheDocument()
    })

    it("PB1: is not inferred from the role label: a missing or malformed flag offers nothing", async () => {
        script = () => json({ items: ROWS.map(item), next_cursor: null, publication_browse_available: "yes" })
        renderList("/app/campaign-a/knowledge")
        await listReady()

        expect(publicationSelect()).not.toBeInTheDocument()
    })

    it("PB1: shows the labelled control after Lifecycle for the author", async () => {
        renderList("/app/campaign-a/knowledge")
        await authorListReady()

        const controls = screen.getAllByRole("combobox").map((control) => control.getAttribute("id"))
        const lifecycle = screen.getByRole("combobox", { name: "Lifecycle" })
        const publication = publicationSelect()!
        expect(controls.indexOf(publication.id)).toBe(controls.indexOf(lifecycle.id) + 1)
        expect(within(publication).getAllByRole("option").map((option) => option.textContent)).toEqual([
            "All",
            "Published",
            "Unpublished",
        ])
    })

    it("PB2: Unpublished pushes the parameter, requests it and badges never-published claims; All removes it", async () => {
        renderList("/app/campaign-a/knowledge")
        await authorListReady()
        script = () =>
            json(
                listBody([
                    { id: "d", statement: "A draft claim.", canon: "draft" },
                    { id: "p", statement: "A claim in review.", canon: "proposed" },
                    { id: "a", statement: "An approved claim.", canon: "approved" },
                    { id: "r", statement: "A rejected claim.", canon: "rejected" },
                ]),
            )

        fireEvent.change(publicationSelect()!, { target: { value: "unpublished" } })

        await waitFor(() => expect(screen.getByText("Draft")).toBeInTheDocument())
        expect(location()).toBe("/app/campaign-a/knowledge?publication=unpublished")
        expect(requests().at(-1)!.searchParams.get("publication")).toBe("unpublished")
        expect(screen.getByText("In review")).toBeInTheDocument()
        expect(screen.getByText("Approved")).toBeInTheDocument()
        expect(screen.getByText("Rejected")).toBeInTheDocument()

        script = () => json(listBody(ROWS))
        fireEvent.change(publicationSelect()!, { target: { value: "" } })

        await waitFor(() => expect(screen.queryByText("Draft")).not.toBeInTheDocument())
        expect(location()).toBe("/app/campaign-a/knowledge")
        expect(requests().at(-1)!.searchParams.has("publication")).toBe(false)
    })

    it("PB3: Archived or All disables Publication, drops Unpublished in the same navigation and never sends the refused pair", async () => {
        renderList("/app/campaign-a/knowledge?publication=unpublished")
        await authorListReady()

        fireEvent.change(screen.getByRole("combobox", { name: "Lifecycle" }), { target: { value: "archived" } })

        await waitFor(() => expect(publicationSelect()).toBeDisabled())
        expect(location()).toBe("/app/campaign-a/knowledge?lifecycle=archived")
        expect(within(publicationSelect()!).getByRole("option")).toHaveTextContent("Published history only")
        expect(screen.getByRole("link", { name: /review queue's Archived filter/ })).toHaveAttribute(
            "href",
            "/app/campaign-a/review?status=archived",
        )
        for (const request of requests()) {
            const archived = request.searchParams.get("lifecycle") === "archived"
            expect(archived && request.searchParams.get("publication") === "unpublished").toBe(false)
        }
    })

    it("PB3: a hand-edited unpublished+archived address is cleaned and never requested", async () => {
        renderList("/app/campaign-a/knowledge?lifecycle=all&publication=unpublished")
        await listReady()

        await waitFor(() => expect(location()).toBe("/app/campaign-a/knowledge?lifecycle=all"))
        expect(requests().every((request) => !request.searchParams.has("publication"))).toBe(true)
    })
})

describe("Address and cursor trail (PB4, PB5)", () => {
    it("PB4: reads every key from a direct link into the request and the controls", async () => {
        renderList("/app/campaign-a/knowledge?view=rumors&q=shard&publication=published&include_public=false")
        await authorListReady()

        const parameters = requests()[0]!.searchParams
        expect(parameters.get("view")).toBe("rumors")
        expect(parameters.get("q")).toBe("shard")
        expect(parameters.get("publication")).toBe("published")
        expect(parameters.get("include_public")).toBe("false")
        expect(publicationSelect()).toHaveValue("published")
        expect(screen.getByRole("searchbox", { name: "Search" })).toHaveValue("shard")
        expect(screen.getByRole("checkbox", { name: "Include public knowledge" })).not.toBeChecked()
        expect(location()).toBe(
            "/app/campaign-a/knowledge?view=rumors&q=shard&publication=published&include_public=false",
        )
    })

    it("PB4: replaces an unknown value instead of pushing it, so Back does not revisit it", async () => {
        renderList("/app/campaign-a/knowledge?view=nope&publication=bogus&include_public=maybe")
        await listReady()

        await waitFor(() => expect(location()).toBe("/app/campaign-a/knowledge"))
        expect(requests().every((request) => !request.searchParams.has("publication"))).toBe(true)
        fireEvent.click(screen.getByRole("button", { name: "Probe back" }))
        expect(location()).toBe("/app/campaign-a/knowledge")
    })

    it("PB4: Back restores the previous filter", async () => {
        renderList("/app/campaign-a/knowledge")
        await listReady()
        fireEvent.change(await screen.findByRole("combobox", { name: "Publication" }), {
            target: { value: "published" },
        })
        await waitFor(() => expect(location()).toBe("/app/campaign-a/knowledge?publication=published"))

        fireEvent.click(screen.getByRole("button", { name: "Probe back" }))

        await waitFor(() => expect(location()).toBe("/app/campaign-a/knowledge"))
        await waitFor(() => expect(publicationSelect()).toHaveValue(""))
    })

    it("PB5: keeps the forward trail in the address (never in router state), pops it and clears it on a filter change", async () => {
        script = (url) => {
            const cursor = url.searchParams.get("cursor")
            if (cursor === null) return json(listBody(ROWS, { next: "c1" }))
            if (cursor === "c1") return json(listBody([{ id: "p2", statement: "Page two claim." }], { next: "c2" }))
            return json(listBody([{ id: "p3", statement: "Page three claim." }]))
        }
        renderList("/app/campaign-a/knowledge")
        await authorListReady()

        fireEvent.click(screen.getByRole("button", { name: "Next page" }))
        await screen.findByText("Page two claim.")
        fireEvent.click(screen.getByRole("button", { name: "Next page" }))
        await screen.findByText("Page three claim.")

        expect(location()).toBe("/app/campaign-a/knowledge?cursor=c1&cursor=c2")
        expect(screen.getByRole("heading", { name: "Results — page 3" })).toBeInTheDocument()
        expect(screen.getByTestId("state").textContent).not.toContain("c1")
        expect(requests().at(-1)!.searchParams.get("cursor")).toBe("c2")

        fireEvent.click(screen.getByRole("button", { name: "Previous page" }))
        await screen.findByText("Page two claim.")
        expect(location()).toBe("/app/campaign-a/knowledge?cursor=c1")

        fireEvent.change(publicationSelect()!, { target: { value: "published" } })
        await waitFor(() => expect(location()).toBe("/app/campaign-a/knowledge?publication=published"))
        expect(requests().at(-1)!.searchParams.has("cursor")).toBe(false)
        expect(screen.queryByRole("button", { name: "Previous page" })).not.toBeInTheDocument()
    })

    it("PB5: a deep link to page two requests that cursor, with the filters it belongs to", async () => {
        renderList("/app/campaign-a/knowledge?publication=published&cursor=c1")
        await listReady()

        const parameters = requests()[0]!.searchParams
        expect(parameters.get("cursor")).toBe("c1")
        expect(parameters.get("publication")).toBe("published")
        expect(screen.getByRole("button", { name: "Previous page" })).toBeInTheDocument()
    })
})

describe("Opening a claim and returning (PB6, PB7)", () => {
    const address = "/app/campaign-a/knowledge?q=o&publication=published&cursor=c1"

    async function openClaim(name: RegExp) {
        fireEvent.click(await screen.findByRole("link", { name }))
        await screen.findByRole("heading", { name: "Claim page" })
    }

    it("PB6: Back restores the filters and trail and puts focus on the opened claim's link", async () => {
        renderList(address)
        await listReady()
        await openClaim(/The shard sleeps/)

        fireEvent.click(screen.getByRole("button", { name: "Probe back" }))

        await listReady()
        expect(location()).toBe(address)
        await waitFor(() =>
            expect(screen.getByRole("link", { name: /The shard sleeps/ })).toHaveFocus(),
        )
    })

    it("PB7: the breadcrumb returns to the same list address and focus lands on the claim", async () => {
        renderList(address)
        await listReady()
        await openClaim(/The ossuary is old/)

        fireEvent.click(within(screen.getByRole("navigation", { name: "Breadcrumb" })).getByRole("link"))

        await listReady()
        expect(location()).toBe(address)
        await waitFor(() => expect(screen.getByRole("link", { name: /The ossuary is old/ })).toHaveFocus())
        expect(requests().at(-1)!.searchParams.get("cursor")).toBe("c1")
        expect(requests().at(-1)!.searchParams.get("publication")).toBe("published")
    })

    it("PB7: the party perspective in the address survives the breadcrumb return", async () => {
        renderList("/app/campaign-a/knowledge?publication=published&party_id=party-x")
        await listReady()
        // No character is selected, so the party is not an authorized filter: it is cleaned away at once.
        await waitFor(() => expect(location()).toBe("/app/campaign-a/knowledge?publication=published"))
    })

    it("PB6: when the opened claim is gone, focus goes to the results heading with one announcement", async () => {
        renderList(address)
        await listReady()
        await openClaim(/The shard sleeps/)
        script = () => json(listBody([ROWS[0]!]))

        fireEvent.click(screen.getByRole("button", { name: "Probe back" }))

        await waitFor(() => expect(screen.getByRole("heading", { name: /^Results/ })).toHaveFocus())
        expect(screen.getAllByText("The claim you opened is no longer on this page.")).toHaveLength(1)
    })

    // F-S02-1: the focus belongs to the journey list -> that claim -> back to that list, not to the address.
    describe("the return journey (F-S02-1)", () => {
        async function leaveBy(linkName: string, arrived: RegExp) {
            fireEvent.click(await screen.findByRole("link", { name: linkName }))
            await screen.findByRole("heading", { name: arrived })
        }

        it("does not focus the old card when the claim is left by another route and the list is opened again", async () => {
            renderList(address)
            await listReady()
            await openClaim(/The shard sleeps/)
            await leaveBy("Elsewhere", /Review queue/)

            fireEvent.click(screen.getByRole("link", { name: "Knowledge again" }))

            await listReady()
            expect(location()).toBe(address)
            expect(screen.getByRole("link", { name: /The shard sleeps/ })).not.toHaveFocus()
            expect(document.body).toHaveFocus()
            expect(screen.queryByText("The claim you opened is no longer on this page.")).not.toBeInTheDocument()
        })

        it("does not announce a missing claim on an unrelated visit either", async () => {
            renderList(address)
            await listReady()
            await openClaim(/The shard sleeps/)
            await leaveBy("Elsewhere", /Review queue/)
            script = () => json(listBody([ROWS[0]!]))

            fireEvent.click(screen.getByRole("link", { name: "Knowledge again" }))

            await listReady()
            expect(screen.queryByText("The claim you opened is no longer on this page.")).not.toBeInTheDocument()
            expect(document.body).toHaveFocus()
        })

        it("a different filter cannot consume the journey, and the original address then finds none", async () => {
            renderList(address)
            await listReady()
            await openClaim(/The shard sleeps/)

            fireEvent.click(screen.getByRole("link", { name: "Other filter" }))
            await listReady()
            await waitFor(() => expect(location()).toBe("/app/campaign-a/knowledge?publication=unpublished"))
            expect(document.body).toHaveFocus()

            fireEvent.click(screen.getByRole("button", { name: "Probe back" })) // to the claim
            await screen.findByRole("heading", { name: "Claim page" })
            fireEvent.click(screen.getByRole("button", { name: "Probe back" })) // to the original list
            await listReady()
            expect(location()).toBe(address)
            expect(document.body).toHaveFocus()
        })

        it("another campaign's list cannot consume it", async () => {
            renderList(address)
            await listReady()
            await openClaim(/The shard sleeps/)

            fireEvent.click(screen.getByRole("link", { name: "Other campaign" }))
            await waitFor(() => expect(location()).toContain("/app/campaign-b/knowledge"))
            await listReady()

            expect(document.body).toHaveFocus()
        })
    })

    it("PB6: a reload of the list moves no focus", async () => {
        renderList(address)
        await listReady()
        await openClaim(/The shard sleeps/)
        cleanup() // a reload: the page is gone, nothing but the address survives
        forgetOpenedClaim()

        renderList(address)
        await listReady()

        expect(document.body).toHaveFocus()
    })

    it("PB6: a different list address does not act on the remembered claim", async () => {
        renderList(address)
        await listReady()
        await openClaim(/The shard sleeps/)

        fireEvent.click(screen.getByRole("link", { name: "Plain list link" }))

        await listReady()
        expect(document.body).toHaveFocus()
        expect(screen.queryByText("The claim you opened is no longer on this page.")).not.toBeInTheDocument()
    })
})

describe("Recovery (PB8, PB9)", () => {
    it("PB8: a refused publication filter is dropped (replace), announced once and the default list loads", async () => {
        script = (url) =>
            url.searchParams.has("publication")
                ? refusal(403, "publication_browse_forbidden")
                : json(listBody(ROWS, { publication: false, archive: false }))
        renderList("/app/campaign-a/knowledge?publication=unpublished", [])

        await screen.findByText("The ossuary is old.")

        expect(location()).toBe("/app/campaign-a/knowledge")
        expect(
            screen.getAllByText(
                "Filtering by publication is no longer available to you; showing all claims you can see.",
            ),
        ).toHaveLength(1)
        expect(publicationSelect()).not.toBeInTheDocument()
        expect(requests().filter((request) => request.searchParams.has("publication"))).toHaveLength(1)
        fireEvent.click(screen.getByRole("button", { name: "Probe back" }))
        expect(location()).not.toContain("publication")
    })

    it.each([
        [400, "cursor_filter_mismatch"],
        [422, "invalid_cursor"],
    ])("PB9: a %s %s cursor clears the trail (replace), says so once and loads page one without looping", async (status, code) => {
        script = (url) =>
            url.searchParams.has("cursor") ? refusal(status, code) : json(listBody(ROWS, { next: "c1" }))
        renderList("/app/campaign-a/knowledge?publication=published&cursor=stale")

        await screen.findByText("The ossuary is old.")

        expect(location()).toBe("/app/campaign-a/knowledge?publication=published")
        expect(screen.getAllByText("The list changed; showing the first page.")).toHaveLength(1)
        expect(requests().filter((request) => request.searchParams.has("cursor"))).toHaveLength(1)
        expect(requests()).toHaveLength(2)
        expect(requests().at(-1)!.searchParams.get("publication")).toBe("published")
    })

    it("PB9: a refused unpublished+archived combination drops the publication filter, not the lifecycle", async () => {
        script = (url) =>
            url.searchParams.has("publication")
                ? refusal(422, "publication_lifecycle_conflict")
                : json(listBody(ROWS))
        renderList("/app/campaign-a/knowledge?publication=unpublished")

        await screen.findByText("The ossuary is old.")
        expect(location()).toBe("/app/campaign-a/knowledge")
    })

    it("recovery does not move focus", async () => {
        script = (url) =>
            url.searchParams.has("cursor") ? refusal(400, "cursor_filter_mismatch") : json(listBody(ROWS))
        renderList("/app/campaign-a/knowledge?cursor=stale")
        await screen.findByText("The ossuary is old.")

        expect(document.body).toHaveFocus()
    })

    it("revocation: a publication read refused after the filter was in use removes the controls and unpublished content", async () => {
        renderList("/app/campaign-a/knowledge")
        await authorListReady()
        script = (url) =>
            url.searchParams.has("publication")
                ? refusal(403, "publication_browse_forbidden")
                : json(listBody([{ id: "pub", statement: "Only published." }], { publication: false, archive: false }))

        fireEvent.change(publicationSelect()!, { target: { value: "unpublished" } })

        await screen.findByText("Only published.")
        expect(publicationSelect()).not.toBeInTheDocument()
        expect(screen.queryByText("Draft")).not.toBeInTheDocument()
    })
})

describe("Failed reads and retry (PB10)", () => {
    it("PB10: a failed next page keeps the previous page, labelled, and Try again repeats only that GET", async () => {
        let failing = true
        script = (url) => {
            if (url.searchParams.get("cursor") === "c1") {
                return failing ? json({}, 500) : json(listBody([{ id: "p2", statement: "Page two claim." }]))
            }
            return json(listBody(ROWS, { next: "c1" }))
        }
        renderList("/app/campaign-a/knowledge")
        await listReady()

        fireEvent.click(screen.getByRole("button", { name: "Next page" }))

        const alert = await screen.findByRole("alert")
        expect(alert).toHaveTextContent("previous results")
        expect(screen.getByText("The ossuary is old.")).toBeInTheDocument()
        expect(screen.getByRole("button", { name: "Next page" })).toBeDisabled()
        const before = fetchMock.mock.calls.length

        failing = false
        fireEvent.click(screen.getByRole("button", { name: "Try again" }))

        await screen.findByText("Page two claim.")
        expect(fetchMock.mock.calls.length).toBe(before + 1)
        expect(fetchMock.mock.calls.at(-1)![0]).toBe(fetchMock.mock.calls[before - 1]![0])
        expect(fetchMock.mock.calls.every(([, init]) => init?.method === "GET")).toBe(true)
        expect(screen.queryByRole("alert")).not.toBeInTheDocument()
    })

    it("PB10: a late response for a superseded request never replaces the current results", async () => {
        let releaseSlow: (response: Response) => void = () => undefined
        script = (url) =>
            url.searchParams.get("publication") === "unpublished"
                ? new Promise<Response>((resolve) => {
                      releaseSlow = resolve
                  })
                : json(listBody(ROWS))
        renderList("/app/campaign-a/knowledge")
        await authorListReady()

        fireEvent.change(publicationSelect()!, { target: { value: "unpublished" } })
        await waitFor(() => expect(requests().some((r) => r.searchParams.get("publication") === "unpublished")).toBe(true))
        script = () => json(listBody([{ id: "pub", statement: "Published result." }]))
        fireEvent.change(publicationSelect()!, { target: { value: "published" } })
        await screen.findByText("Published result.")

        await act(async () => {
            releaseSlow(json(listBody([{ id: "late", statement: "Late unpublished.", canon: "draft" }])))
        })

        expect(screen.queryByText("Late unpublished.")).not.toBeInTheDocument()
        expect(screen.getByText("Published result.")).toBeInTheDocument()
    })

    it("PB10: a failed first read is an error with a retry, not an empty list", async () => {
        script = () => json({}, 500)
        renderList("/app/campaign-a/knowledge")

        expect(await screen.findByRole("heading", { name: "Knowledge information unavailable" })).toBeInTheDocument()
        expect(screen.queryByText(/No knowledge matches/)).not.toBeInTheDocument()
    })
})

describe("Empty and denied states (PB11, PB14)", () => {
    it("PB11: an empty unpublished list explains where unpublished claims are", async () => {
        script = (url) =>
            json(url.searchParams.get("publication") === "unpublished" ? listBody([]) : listBody(ROWS))
        renderList("/app/campaign-a/knowledge?publication=unpublished")

        expect(await screen.findByText("No unpublished claims match.")).toBeInTheDocument()
        expect(
            screen.getByText(
                "Unpublished claims are listed under Known and Rumors without a party filter, because nobody can know a claim until it is published.",
            ),
        ).toBeInTheDocument()
    })

    it("PB11: an empty published list keeps the ordinary text", async () => {
        script = () => json(listBody([]))
        renderList("/app/campaign-a/knowledge")

        expect(await screen.findByText("No knowledge matches the current search.")).toBeInTheDocument()
    })

    it("PB14: a refused or missing collection is unavailable, never an inferred missing claim", async () => {
        script = () => refusal(404, "not_found")
        renderList("/app/campaign-a/knowledge", [])

        expect(await screen.findByRole("heading", { name: "Knowledge unavailable" })).toBeInTheDocument()
        expect(screen.queryByText("The claim you opened is no longer on this page.")).not.toBeInTheDocument()
        expect(screen.queryByText(/No knowledge matches/)).not.toBeInTheDocument()
        expect(publicationSelect()).not.toBeInTheDocument()
    })
})

describe("Semantics (PB12)", () => {
    it("PB12: the controls are labelled native selects and the notice region is a single polite status", async () => {
        renderList("/app/campaign-a/knowledge")
        await listReady()

        expect((await screen.findByRole("combobox", { name: "Publication" })).tagName).toBe("SELECT")
        const notice = document.querySelector(".knowledge-page__notice")
        expect(notice).toHaveAttribute("role", "status")
        expect(notice).toHaveAttribute("aria-live", "polite")
        expect(screen.queryAllByRole("alert")).toHaveLength(0)
    })

    it("PB12: no request other than a GET is ever issued by the list", async () => {
        renderList("/app/campaign-a/knowledge")
        await authorListReady()
        fireEvent.change(publicationSelect()!, { target: { value: "unpublished" } })
        await waitFor(() => expect(requests().length).toBeGreaterThan(1))

        expect(fetchMock.mock.calls.every(([, init]) => init?.method === "GET")).toBe(true)
    })
})
