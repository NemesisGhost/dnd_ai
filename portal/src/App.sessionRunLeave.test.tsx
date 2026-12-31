import { act, fireEvent, screen, waitFor, within } from "@testing-library/react"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"
import { installCampaignShellMocks, openApp } from "./test/campaignRoutes"
import type { MockServer } from "./test/authoringHarness"

vi.mock("./hooks/useSessionBootstrap", () => ({ useSessionBootstrap: vi.fn() }))
vi.mock("./api/userPreferences", () => ({
    recordLastVisitedCampaign: vi.fn(() => Promise.resolve()),
}))

// F-C22-022 (P15-C22-S02-T25): what is typed on the Run page and not yet sent is protected like any other
// unsaved input (docs/reference/portal-behavior.md, "Unsaved changes"): a path change asks first and closing
// the tab prompts. Section and stage changes keep the path and stay free (guide H2).

const S = "/campaigns/mundivita/sessions/s1"
const RUN = "/app/mundivita/sessions/s1/run"
const AWAY = "/app/mundivita/quests"
const GUARD = { name: "Discard unsaved input?" }

const MIRA = {
    session_participant_id: "p1",
    character_id: "c9",
    character_name: "Mira",
    character_kind: "npc",
    participation_role: "npc",
    added_at: "2026-10-12T19:00:00Z",
    removed_at: null,
}

function playing(extra: Record<string, unknown> = {}) {
    return {
        session_id: "s1",
        session_number: 1,
        title: "The Hollow Road",
        status_code: "active",
        started_at: "2026-10-12T19:30:00Z",
        ended_at: null,
        summary: null,
        start_world_time_id: null,
        end_world_time_id: null,
        scheduled_for: null,
        play_status: "in_progress",
        row_version: 3,
        available_actions: ["update", "manage_participants", "log", "end"],
        participants: [MIRA],
        participant_role_options: { player_character: ["player_character", "guest"], npc: ["npc", "guest"] },
        events: [],
        ...extra,
    }
}

let server: MockServer

beforeEach(() => {
    server = installCampaignShellMocks()
    server.on("GET", S, { body: playing() })
    server.on("GET", "/campaigns/mundivita/clock", {
        body: { current: { world_time_id: "t1", display: "Year 1" }, row_version: 1, inherited: false, last_event_id: "e1" },
    })
    server.on("GET", "/campaigns/mundivita/authoring/encounters?session_id=s1", { body: { items: [] } })
    server.on("GET", "/campaigns/mundivita/calendars", { body: { calendars: [] } })
    server.on("GET", "/campaigns/mundivita/parties", { body: { can_create: true, items: [] } })
    server.on("GET", /authoring\/routes\?location_id=/, { body: { items: [] } })
    server.on("GET", /\/campaigns\/mundivita\/world\/search/, {
        body: {
            items: [{ entity_id: "l1", category: "location", entity_type_code: "town", name: "Hollowmere", summary: null }],
            next_cursor: null,
        },
    })
    server.on("GET", "/campaigns/mundivita/authoring/items", {
        body: {
            items: [
                {
                    item_instance_id: "i1",
                    name: "Sword",
                    definition_name: "Longsword",
                    category_label: "Weapon",
                    canon_status: "canon",
                    lifecycle_status: "active",
                    holder_name: null,
                    is_destroyed: false,
                },
            ],
        },
    })
})

afterEach(() => {
    vi.unstubAllGlobals()
})

type Router = ReturnType<typeof openApp>["router"]

async function leave(router: Router) {
    await act(async () => {
        void router.navigate(AWAY)
    })
}

function unloadPrevented(): boolean {
    const event = new Event("beforeunload", { cancelable: true })
    act(() => {
        window.dispatchEvent(event)
    })
    return event.defaultPrevented
}

describe("leaving the Run page with typed input", () => {
    it("L0 leaves without asking when nothing is typed", async () => {
        const { router } = openApp(`${RUN}?section=log`)
        await screen.findByLabelText(/What happened/)
        expect(unloadPrevented()).toBe(false)
        await leave(router)
        await waitFor(() => expect(router.state.location.pathname).toBe(AWAY))
        expect(screen.queryByRole("dialog", GUARD)).toBeNull()
    })

    it("L1 asks before leaving with a typed log entry and GM notes; Keep editing keeps both", async () => {
        const { router } = openApp(`${RUN}?section=log`)
        fireEvent.change(await screen.findByLabelText(/What happened/), { target: { value: "Dawn breaks." } })
        fireEvent.change(screen.getByLabelText("GM notes"), { target: { value: "The cult watches." } })
        expect(unloadPrevented()).toBe(true)
        await leave(router)
        const dialog = await screen.findByRole("dialog", GUARD)
        expect(dialog).toHaveTextContent("You have entered a log entry and GM notes. It has not been sent.")
        expect(router.state.location.pathname).toBe("/app/mundivita/sessions/s1/run")
        fireEvent.click(within(dialog).getByRole("button", { name: "Keep editing" }))
        await waitFor(() => expect(screen.queryByRole("dialog", GUARD)).toBeNull())
        expect(router.state.location.pathname).toBe("/app/mundivita/sessions/s1/run")
        expect(screen.getByLabelText(/What happened/)).toHaveValue("Dawn breaks.")
        expect(screen.getByLabelText("GM notes")).toHaveValue("The cult watches.")
        expect(server.callsTo("POST", /./)).toHaveLength(0)
    })

    it("L2 Discard leaves and sends nothing", async () => {
        const { router } = openApp(`${RUN}?section=log`)
        fireEvent.change(await screen.findByLabelText(/What happened/), { target: { value: "Dawn breaks." } })
        await leave(router)
        fireEvent.click(within(await screen.findByRole("dialog", GUARD)).getByRole("button", { name: "Discard" }))
        await waitFor(() => expect(router.state.location.pathname).toBe(AWAY))
        expect(server.callsTo("POST", /./)).toHaveLength(0)
    })

    it("L3 moving between sections and stages is not leaving (H2)", async () => {
        const { router } = openApp(`${RUN}?section=log`)
        fireEvent.change(await screen.findByLabelText(/What happened/), { target: { value: "Dawn breaks." } })
        fireEvent.click(screen.getByRole("link", { name: "Travel" }))
        expect(await screen.findByRole("form", { name: "Record travel" })).toBeVisible()
        fireEvent.click(screen.getByRole("link", { name: "3. Wrap up" }))
        fireEvent.click(screen.getByRole("link", { name: "2. Run session" }))
        expect(screen.queryByRole("dialog", GUARD)).toBeNull()
        expect(router.state.location.pathname).toBe("/app/mundivita/sessions/s1/run")
        fireEvent.click(screen.getByRole("link", { name: "Session log" }))
        expect(await screen.findByLabelText(/What happened/)).toHaveValue("Dawn breaks.")
    })

    it("L4 a recorded entry is no longer unsaved", async () => {
        server.on("POST", `${S}/log`, { status: 201, body: { session_id: "s1", row_version: 3, changed: true, event_id: "ev1" } })
        const { router } = openApp(`${RUN}?section=log`)
        fireEvent.change(await screen.findByLabelText(/What happened/), { target: { value: "Dawn breaks." } })
        fireEvent.click(screen.getByRole("button", { name: "Record entry" }))
        await waitFor(() => expect(screen.getByLabelText(/What happened/)).toHaveValue(""))
        // The write stays unresolved until its follow-up read of the session finishes.
        await waitFor(() => expect(unloadPrevented()).toBe(false))
        await leave(router)
        await waitFor(() => expect(router.state.location.pathname).toBe(AWAY))
    })

    it("L5 an entry whose answer was lost still asks after the form is cleared", async () => {
        server.on("POST", `${S}/log`, {
            status: 503,
            body: { error: { code: "service_unavailable", message: "m", correlation_id: "c" } },
        })
        const { router } = openApp(`${RUN}?section=log`)
        fireEvent.change(await screen.findByLabelText(/What happened/), { target: { value: "Dawn breaks." } })
        fireEvent.click(screen.getByRole("button", { name: "Record entry" }))
        await waitFor(() => expect(server.callsTo("POST", `${S}/log`)).toHaveLength(1))
        fireEvent.click(await screen.findByRole("button", { name: "Clear" }))
        await leave(router)
        const dialog = await screen.findByRole("dialog", GUARD)
        expect(dialog).toHaveTextContent("a log entry whose result is not known")
        // F-C22-043: the portal cannot tell whether it was recorded, so it does not say it was not sent.
        expect(dialog).toHaveTextContent("It may not have been saved.")
        expect(dialog).not.toHaveTextContent("It has not been sent.")
        expect(router.state.location.pathname).toBe("/app/mundivita/sessions/s1/run")
    })

    it("L6 asks for an unsent journey", async () => {
        const { router } = openApp(`${RUN}?section=travel`)
        const form = await screen.findByRole("form", { name: "Record travel" })
        fireEvent.click(within(form).getByRole("checkbox", { name: "Mira" }))
        await leave(router)
        expect(await screen.findByRole("dialog", GUARD)).toHaveTextContent("a journey")
        expect(router.state.location.pathname).toBe("/app/mundivita/sessions/s1/run")
    })

    it("L7 a recorded journey leaves only its kept destination, which is not unsaved", async () => {
        server.on("POST", `${S}/travel`, {
            body: { destination_location_id: "l1", session_id: "s1", changed: true, moved: ["c9"], already_there: [], event_id: "ev9" },
        })
        const { router } = openApp(`${RUN}?section=travel`)
        const form = await screen.findByRole("form", { name: "Record travel" })
        fireEvent.focus(within(form).getByRole("combobox", { name: "Destination" }))
        fireEvent.click(await within(form).findByRole("option", { name: /Hollowmere/ }))
        fireEvent.click(within(form).getByRole("checkbox", { name: "Mira" }))
        fireEvent.click(within(form).getByRole("button", { name: "Record travel" }))
        await waitFor(() => expect(server.callsTo("POST", `${S}/travel`)).toHaveLength(1))
        await waitFor(() => expect(within(form).getByRole("checkbox", { name: "Mira" })).not.toBeChecked())
        // The write stays unresolved until its follow-up read of the session finishes.
        await waitFor(() => expect(unloadPrevented()).toBe(false))
        await leave(router)
        await waitFor(() => expect(router.state.location.pathname).toBe(AWAY))
    })

    it("L8 asks for an item award being prepared", async () => {
        const { router } = openApp(`${RUN}?section=award-item`)
        fireEvent.change(await screen.findByRole("combobox", { name: "Item" }), { target: { value: "i1" } })
        await leave(router)
        expect(await screen.findByRole("dialog", GUARD)).toHaveTextContent("an item award")
    })

    it("L9 asks for a typed recap kept after End session is cancelled", async () => {
        const { router } = openApp(`${RUN}?section=end`)
        fireEvent.click(await screen.findByRole("button", { name: "End session" }))
        const end = await screen.findByRole("dialog", { name: "End this session?" })
        fireEvent.change(within(end).getByLabelText(/Recap/), { target: { value: "They reached the hollow." } })
        fireEvent.click(within(end).getByRole("button", { name: "Cancel" }))
        await waitFor(() => expect(screen.queryByRole("dialog", { name: "End this session?" })).toBeNull())
        await leave(router)
        expect(await screen.findByRole("dialog", GUARD)).toHaveTextContent("a recap")
    })

    it("L10 asks for a half-entered campaign time in the clock bar", async () => {
        server.on("GET", /\/campaigns\/mundivita\/world-times/, {
            body: { items: [{ world_time_id: "t2", calendar_id: null, year: null, month_number: null, day: null, hour: null, minute: null, label: "Year 2", precision: "narrative", sort_key: 2, display: "Year 2" }], next_cursor: null },
        })
        const { router } = openApp(`${RUN}?section=log`)
        fireEvent.click(await screen.findByRole("button", { name: "Advance time" }))
        fireEvent.change(await screen.findByRole("combobox", { name: /Advance to/ }), { target: { value: "t2" } })
        await leave(router)
        expect(await screen.findByRole("dialog", GUARD)).toHaveTextContent("a campaign time")
    })
})

// F-C22-043 (P15-C22-S02-T30): what the server has confirmed is not unsent input while the page reads it back.
describe("leaving the Run page while a confirmed write is read back", () => {
    // Confirms the write at once and holds every later read of the session.
    function confirmAndHold(path: string, body: object) {
        let release: () => void = () => {}
        const gate = new Promise<void>((resolve) => (release = resolve))
        server.on("POST", path, () => {
            server.on("GET", S, async () => {
                await gate
                return { status: 500, body: {} }
            })
            return { body }
        })
        return () => release()
    }
    const sent = async (path: string) => {
        await waitFor(() => expect(server.callsTo("POST", path)).toHaveLength(1))
        await act(async () => {})
    }
    const passes = async (router: Router) => {
        await leave(router)
        await waitFor(() => expect(router.state.location.pathname).toBe(AWAY))
        expect(screen.queryByRole("dialog", GUARD)).toBeNull()
    }
    const RECEIPT = { session_id: "s1", row_version: 4, changed: true, event_id: "ev1" }
    const TIMES = {
        body: {
            items: [{ world_time_id: "t2", calendar_id: null, year: null, month_number: null, day: null, hour: null, minute: null, label: "Year 2", precision: "narrative", sort_key: 2, display: "Year 2" }],
            next_cursor: null,
        },
    }

    it("W1 asks nothing after a log entry, including its chosen time", async () => {
        server.on("GET", /\/campaigns\/mundivita\/world-times/, TIMES)
        const release = confirmAndHold(`${S}/log`, RECEIPT)
        const { router } = openApp(`${RUN}?section=log`)
        fireEvent.change(await screen.findByLabelText(/What happened/), { target: { value: "Dawn breaks." } })
        fireEvent.change(await screen.findByRole("combobox", { name: /^When/ }), { target: { value: "t2" } })
        fireEvent.click(screen.getByRole("button", { name: "Record entry" }))
        await sent(`${S}/log`)
        expect(unloadPrevented()).toBe(false)
        await passes(router)
        release()
    })

    it("W2 still asks about an entry typed while the last one is read back, as not sent", async () => {
        const release = confirmAndHold(`${S}/log`, RECEIPT)
        const { router } = openApp(`${RUN}?section=log`)
        fireEvent.change(await screen.findByLabelText(/What happened/), { target: { value: "Dawn breaks." } })
        fireEvent.click(screen.getByRole("button", { name: "Record entry" }))
        await sent(`${S}/log`)
        fireEvent.change(screen.getByLabelText(/What happened/), { target: { value: "Noon." } })
        await leave(router)
        const dialog = await screen.findByRole("dialog", GUARD)
        expect(dialog).toHaveTextContent("You have entered a log entry. It has not been sent.")
        release()
    })

    it("W3 asks nothing after a journey", async () => {
        const release = confirmAndHold(`${S}/travel`, {
            destination_location_id: "l1", session_id: "s1", changed: true, moved: ["c9"], already_there: [], event_id: "ev9",
        })
        const { router } = openApp(`${RUN}?section=travel`)
        const form = await screen.findByRole("form", { name: "Record travel" })
        fireEvent.focus(within(form).getByRole("combobox", { name: "Destination" }))
        fireEvent.click(await within(form).findByRole("option", { name: /Hollowmere/ }))
        fireEvent.click(within(form).getByRole("checkbox", { name: "Mira" }))
        fireEvent.click(within(form).getByRole("button", { name: "Record travel" }))
        await sent(`${S}/travel`)
        await passes(router)
        release()
    })

    it("W4 asks nothing after the session is ended with a recap", async () => {
        const release = confirmAndHold(`${S}/end`, RECEIPT)
        const { router } = openApp(`${RUN}?section=end`)
        fireEvent.click(await screen.findByRole("button", { name: "End session" }))
        const end = await screen.findByRole("dialog", { name: "End this session?" })
        fireEvent.change(within(end).getByLabelText(/Recap/), { target: { value: "They reached the hollow." } })
        fireEvent.click(within(end).getByRole("button", { name: /^End session/ }))
        await sent(`${S}/end`)
        await passes(router)
        release()
    })

    it("W5 asks nothing after the session is started at a chosen time", async () => {
        server.on("GET", S, { body: playing({ started_at: null, play_status: "scheduled", available_actions: ["update", "start"] }) })
        server.on("GET", /\/campaigns\/mundivita\/world-times/, TIMES)
        const release = confirmAndHold(`${S}/start`, RECEIPT)
        const { router } = openApp(`${RUN}?section=log`)
        fireEvent.change(await screen.findByRole("combobox", { name: /Starts at/ }), { target: { value: "t2" } })
        fireEvent.click(screen.getByRole("button", { name: "Start session" }))
        await sent(`${S}/start`)
        await passes(router)
        release()
    })
})
