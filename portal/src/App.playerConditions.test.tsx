import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react"
import { RouterProvider, createMemoryRouter } from "react-router"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"
import App from "./App"
import { RouteSessionProvider } from "./context/RouteSessionProvider"
import { ThemeProvider } from "./themes/ThemeProvider"
import { sessionBootstrapFixture } from "./fixtures/sessionBootstrap"
import { useSessionBootstrap } from "./hooks/useSessionBootstrap"
import { openApp } from "./test/campaignRoutes"
import { installMockServer } from "./test/authoringHarness"
import type { MockServer } from "./test/authoringHarness"

// P15-C20-S02 F-S02-1: the GM's designation of the conditions players may manage is reached from Game master tools
// on Campaign Home, on its own page gated by campaign `canon.edit`, never by `access.manage`. These run the whole App
// over a memory router with the bootstrap's capabilities as the persona: they prove the entry point, the gate, the
// requests and what stays on screen, not real-browser behavior.

vi.mock("./hooks/useSessionBootstrap", () => ({ useSessionBootstrap: vi.fn() }))
vi.mock("./api/userPreferences", () => ({
    recordLastVisitedCampaign: vi.fn(() => Promise.resolve()),
}))

const API = "/campaigns/mundivita"
const PAGE = "/app/mundivita/player-conditions"
const LIST = `${API}/self-manageable-conditions`
const OPTIONS = `${API}/authoring/npc-runtime-options`
const END = (id: string) => `${LIST}/${id}/end`
const POISONED = "00000000-0000-4000-8000-0000000000b1"
const PRONE = "00000000-0000-4000-8000-0000000000b2"
const GM_ONLY = ["campaign.view", "canon.edit"]
const MANAGER_ONLY = ["campaign.view", "access.manage"]
const BOTH = ["campaign.view", "access.manage", "canon.edit"]

const SETTINGS_BODY = {
    campaign_id: "mundivita",
    name: "Mundivita",
    description: null,
    lifecycle_status: "active",
    row_version: 4,
    world: { world_id: "w1", name: "Eberron" },
    timeline: { timeline_id: "t1", name: "Main" },
    ruleset_version: { ruleset_version_id: "rv1", ruleset_display_name: "D&D 5e", version_label: "2024" },
    available_actions: ["update", "archive"],
    blocked_actions: [],
}

let server: MockServer
let designated: { condition_id: string; code: string; name: string }[]
let listGate: (() => { status: number; body: unknown }) | null

const refusal = (status: number, code: string) => ({ status, body: { error: { code, message: "m", correlation_id: "x" } } })

beforeEach(() => {
    // The shell's reads, with a Campaign Home summary (the first registered handler wins).
    server = installMockServer()
    server.on("GET", /^\/campaigns\/mundivita\/summary/, {
        body: { current_session: null, previous_session_recap: null, recent_events: [] },
    })
    server.on("GET", /^\/campaigns\/[^/]+\/world\/search/, { body: { items: [], next_cursor: null } })
    server.on("GET", /^\/worlds\?/, { body: { items: [], next_cursor: null } })
    designated = [{ condition_id: POISONED, code: "poisoned", name: "Poisoned" }]
    listGate = null
    server.on("GET", LIST, () => listGate?.() ?? { body: designated })
    server.on("GET", OPTIONS, {
        body: {
            conditions: [
                { value: POISONED, label: "Poisoned", code: "poisoned" },
                { value: PRONE, label: "Prone", code: "prone" },
            ],
            resources: [],
        },
    })
    server.on("POST", LIST, (call) => {
        const id = (call.body as { condition_id: string }).condition_id
        designated = [...designated, { condition_id: id, code: "prone", name: "Prone" }]
        return { body: { condition_id: id, changed: true } }
    })
    server.on("POST", END(POISONED), () => {
        designated = designated.filter((d) => d.condition_id !== POISONED)
        return { body: { condition_id: POISONED, changed: true } }
    })
})

afterEach(() => {
    vi.unstubAllGlobals()
})

const designationCalls = () => server.calls.filter((c) => c.path === LIST || c.path === OPTIONS || c.path.startsWith(`${LIST}/`))
const gmTools = () => screen.queryByRole("region", { name: "Game master tools" })

async function openFromHome(capabilities: string[]) {
    const app = openApp("/app/mundivita/home", capabilities)
    await screen.findByRole("heading", { level: 1 })
    return app
}

describe("a GM with canon.edit and without access.manage", () => {
    it("finds the page in Game master tools, loads the designations, designates and stops", async () => {
        await openFromHome(GM_ONLY)
        const link = await within(await screen.findByRole("region", { name: "Game master tools" })).findByRole("link", {
            name: "Conditions players may manage",
        })
        expect(link).toHaveAttribute("href", PAGE)
        fireEvent.click(link)
        expect(await screen.findByRole("heading", { level: 1, name: "Conditions players may manage" })).toBeInTheDocument()
        expect(await screen.findByRole("button", { name: "Stop Poisoned" })).toBeInTheDocument()

        fireEvent.change(await screen.findByLabelText("Condition to add"), { target: { value: PRONE } })
        fireEvent.click(screen.getByRole("button", { name: "Add" }))
        expect(await screen.findByRole("button", { name: "Stop Prone" })).toBeInTheDocument()
        fireEvent.click(screen.getByRole("button", { name: "Stop Poisoned" }))
        await waitFor(() => expect(screen.queryByRole("button", { name: "Stop Poisoned" })).not.toBeInTheDocument())

        const writes = server.calls.filter((c) => c.method === "POST")
        expect(writes.map((c) => [c.path, c.body])).toEqual([
            [LIST, { condition_id: PRONE }],
            [END(POISONED), {}],
        ])
        for (const write of writes) expect(write.headers["Idempotency-Key"]).toMatch(/\S/)
    })

    it("still cannot open Campaign Settings or access management", async () => {
        openApp("/app/mundivita/settings", GM_ONLY)
        expect(await screen.findByText("You do not have permission to manage this campaign's settings.")).toBeInTheDocument()
        expect(server.calls.some((c) => c.path === `${API}/settings`)).toBe(false)
        // The sidebar offers no Access group (Access Management, Invitations, Audit, Campaign Settings) at all.
        expect(screen.queryByRole("button", { name: /^Access/ })).not.toBeInTheDocument()
        expect(screen.queryByRole("link", { name: "Campaign Settings" })).not.toBeInTheDocument()
        expect(screen.queryByRole("link", { name: "Access Management" })).not.toBeInTheDocument()
        expect(designationCalls()).toEqual([])
        expect(server.calls.some((c) => /\/(access|invitations|members|audit)/.test(c.path))).toBe(false)
    })
})

describe("other personas", () => {
    it("access.manage without canon.edit: no entry point, the page refuses and reads nothing", async () => {
        await openFromHome(MANAGER_ONLY)
        expect(gmTools()).not.toBeInTheDocument()
        expect(screen.queryByRole("link", { name: "Conditions players may manage" })).not.toBeInTheDocument()
        cleanupAndOpen(PAGE, MANAGER_ONLY)
        expect(
            await screen.findByText("You do not have permission to manage which conditions players may manage."),
        ).toBeInTheDocument()
        expect(screen.queryByRole("button", { name: /Stop|Add/ })).not.toBeInTheDocument()
        expect(designationCalls()).toEqual([])
    })

    it("access.manage without canon.edit: Campaign Settings shows no designation panel and reads no designation", async () => {
        server.on("GET", `${API}/settings`, { body: SETTINGS_BODY })
        openApp("/app/mundivita/settings", MANAGER_ONLY)
        await screen.findByRole("textbox", { name: /Campaign name/ })
        expect(screen.queryByRole("heading", { name: "Conditions players may manage" })).not.toBeInTheDocument()
        expect(designationCalls()).toEqual([])
    })

    it("both capabilities: the GM tools entry works and Campaign Settings is unchanged", async () => {
        await openFromHome(BOTH)
        fireEvent.click(await screen.findByRole("link", { name: "Conditions players may manage" }))
        expect(await screen.findByRole("button", { name: "Stop Poisoned" })).toBeInTheDocument()
        // Their Access group and Campaign Settings are unchanged.
        expect(screen.getByRole("button", { name: /^Access/ })).toBeInTheDocument()
        server.on("GET", `${API}/settings`, { body: SETTINGS_BODY })
        cleanupAndOpen("/app/mundivita/settings", BOTH)
        expect(await screen.findByRole("textbox", { name: /Campaign name/ })).toBeInTheDocument()
    })

    it("a member without either: the page refuses and reads nothing", async () => {
        openApp(PAGE, ["campaign.view"])
        expect(
            await screen.findByText("You do not have permission to manage which conditions players may manage."),
        ).toBeInTheDocument()
        expect(designationCalls()).toEqual([])
    })
})

describe("stale protected data", () => {
    it("drops the designations when authorization is lost (a refused change re-reads and the list is denied)", async () => {
        server.on("POST", END(POISONED), () => {
            listGate = () => refusal(403, "forbidden")
            return refusal(403, "forbidden")
        })
        openApp(PAGE, GM_ONLY)
        fireEvent.click(await screen.findByRole("button", { name: "Stop Poisoned" }))
        expect(
            await screen.findByText("You do not have permission to manage which conditions players may manage."),
        ).toBeInTheDocument()
        expect(screen.queryByText("Poisoned")).not.toBeInTheDocument()
        expect(screen.queryByRole("button", { name: /Stop|Add/ })).not.toBeInTheDocument()
        expect(server.calls.filter((c) => c.method === "POST")).toHaveLength(1)
    })

    it("shows nothing from one campaign under another", async () => {
        const OTHER = "/campaigns/other/self-manageable-conditions"
        server.on("GET", OTHER, { body: [{ condition_id: PRONE, code: "prone", name: "Prone" }] })
        server.on("GET", "/campaigns/other/authoring/npc-runtime-options", { body: { conditions: [], resources: [] } })
        const router = openTwoCampaigns(PAGE)
        expect(await screen.findByRole("button", { name: "Stop Poisoned" })).toBeInTheDocument()
        await act(async () => {
            await router.navigate("/app/other/player-conditions")
        })
        expect(await screen.findByRole("button", { name: "Stop Prone" })).toBeInTheDocument()
        expect(screen.queryByRole("button", { name: "Stop Poisoned" })).not.toBeInTheDocument()
        expect(screen.queryByText("Poisoned")).not.toBeInTheDocument()
    })
})

// A second open in the same test: the first render is unmounted first.
function cleanupAndOpen(entry: string, capabilities: string[]) {
    document.body.innerHTML = ""
    openApp(entry, capabilities)
}

// Two campaigns in which the persona is a GM, so one page can be followed by the other.
function openTwoCampaigns(entry: string) {
    const first = { ...sessionBootstrapFixture.campaigns[0]!, capabilities: GM_ONLY }
    const second = { ...first, campaign_id: "other", name: "Other campaign", capabilities: GM_ONLY }
    vi.mocked(useSessionBootstrap).mockReturnValue({
        state: {
            status: "authenticated",
            bootstrap: { ...sessionBootstrapFixture, csrf_token: "csrf", campaigns: [first, second] },
        },
        reload: vi.fn(),
        refresh: vi.fn(),
    })
    const router = createMemoryRouter(
        [
            {
                path: "*",
                element: (
                    <ThemeProvider>
                        <RouteSessionProvider>
                            <App />
                        </RouteSessionProvider>
                    </ThemeProvider>
                ),
            },
        ],
        { initialEntries: [entry] },
    )
    render(<RouterProvider router={router} />)
    return router
}
