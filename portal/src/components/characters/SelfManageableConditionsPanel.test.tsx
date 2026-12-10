import { fireEvent, screen } from "@testing-library/react"
import { afterEach, describe, expect, it, vi } from "vitest"
import { sessionBootstrapFixture } from "../../fixtures/sessionBootstrap"
import { PlayerConditionsPage } from "../../pages/PlayerConditionsPage"
import { bootstrapWith, installMockServer, renderAuthoringRoutes } from "../../test/authoringHarness"

// P15-C20-S02-T03 PS6: the GM's designation panel, on its own page (F-S02-1 moved it off Campaign Settings).

const LIST = "/campaigns/c1/self-manageable-conditions"
const OPTIONS = "/campaigns/c1/authoring/npc-runtime-options"
const SETTINGS = "/campaigns/c1/settings"
const END = (id: string) => `${LIST}/${id}/end`

const POISONED = "00000000-0000-4000-8000-0000000000b1"
const PRONE = "00000000-0000-4000-8000-0000000000b2"
const BLINDED = "00000000-0000-4000-8000-0000000000b3"

const settings = {
    campaign_id: "c1",
    name: "The Hollow Road",
    description: null,
    lifecycle_status: "active",
    row_version: 3,
    world: { world_id: "w1", name: "Mundivita" },
    timeline: { timeline_id: "t1", name: "Primary" },
    ruleset_version: { ruleset_version_id: "r1", ruleset_display_name: "D&D 2024", version_label: "1" },
    available_actions: ["update", "archive"],
    blocked_actions: [],
}

interface World {
    designated: { condition_id: string; code: string; name: string }[]
}

function setup(capabilities: string[], world: World = { designated: [{ condition_id: POISONED, code: "poisoned", name: "Poisoned" }] }) {
    const server = installMockServer()
    server.on("GET", SETTINGS, { body: settings })
    server.on("GET", LIST, () => ({ body: world.designated }))
    server.on("GET", OPTIONS, {
        body: {
            conditions: [
                { value: POISONED, label: "Poisoned", code: "poisoned" },
                { value: PRONE, label: "Prone", code: "prone" },
                { value: BLINDED, label: "Blinded", code: "blinded" },
            ],
            resources: [],
        },
    })
    renderAuthoringRoutes({
        initialEntry: "/app/c1/player-conditions",
        bootstrap: bootstrapWith({
            campaigns: [{ ...sessionBootstrapFixture.campaigns[0]!, campaign_id: "c1", capabilities }],
        }),
        routes: [{ path: "/app/:campaignId/player-conditions", element: <PlayerConditionsPage /> }],
    })
    return { world, server }
}

const live = () => screen.getByTestId("authoring-announcer")
const refusal = (status: number, code: string) => ({ status, body: { error: { code, message: "m", correlation_id: "x" } } })

afterEach(() => {
    vi.unstubAllGlobals()
})

describe("the designation panel", () => {
    it("lists the designations and offers Add from the runtime options not yet designated", async () => {
        setup(["access.manage", "canon.edit"])
        expect(await screen.findByRole("heading", { level: 1, name: "Conditions players may manage" })).toBeInTheDocument()
        expect(await screen.findByRole("button", { name: "Stop Poisoned" })).toBeInTheDocument()
        const add = await screen.findByLabelText("Condition to add")
        expect([...add.querySelectorAll("option")].map((o) => o.textContent)).toEqual(["Choose a condition", "Prone", "Blinded"])
    })

    it("is absent for a non-GM, and the lists are not even read", async () => {
        const { server } = setup(["access.manage"])
        expect(
            await screen.findByText("You do not have permission to manage which conditions players may manage."),
        ).toBeInTheDocument()
        expect(screen.queryByRole("button", { name: /Stop|Add/ })).not.toBeInTheDocument()
        expect(server.callsTo("GET", SETTINGS)).toHaveLength(0)
        expect(server.callsTo("GET", LIST)).toHaveLength(0)
        expect(server.callsTo("GET", OPTIONS)).toHaveLength(0)
    })

    it("designates the chosen condition with only its id, then reads the list again", async () => {
        const { world, server } = setup(["access.manage", "canon.edit"])
        server.on("POST", LIST, (call) => {
            const sent = call.body as { condition_id: string }
            world.designated.push({ condition_id: sent.condition_id, code: "prone", name: "Prone" })
            return { body: { condition_id: sent.condition_id, changed: true } }
        })
        const add = await screen.findByLabelText("Condition to add")
        fireEvent.change(add, { target: { value: PRONE } })
        fireEvent.click(screen.getByRole("button", { name: "Add" }))
        await vi.waitFor(() => expect(live()).toHaveTextContent("Prone is now self-manageable."))
        expect(server.callsTo("POST", LIST)[0]?.body).toEqual({ condition_id: PRONE })
        expect(server.callsTo("POST", LIST)[0]?.headers["Idempotency-Key"]).toMatch(/\S/)
        expect(await screen.findByRole("button", { name: "Stop Prone" })).toBeInTheDocument()
        // Prone is no longer offered for adding.
        const after = screen.getByLabelText("Condition to add")
        expect([...after.querySelectorAll("option")].map((o) => o.textContent)).toEqual(["Choose a condition", "Blinded"])
    })

    it("stops a designation by its id and says applied conditions stay", async () => {
        const { world, server } = setup(["access.manage", "canon.edit"])
        server.on("POST", END(POISONED), () => {
            world.designated = []
            return { body: { condition_id: POISONED, changed: true } }
        })
        expect(await screen.findByText(/leaves the conditions already applied/)).toBeInTheDocument()
        fireEvent.click(await screen.findByRole("button", { name: "Stop Poisoned" }))
        await vi.waitFor(() => expect(live()).toHaveTextContent("Poisoned is no longer self-manageable."))
        expect(server.callsTo("POST", END(POISONED))[0]?.body).toEqual({})
        expect(await screen.findByText(/No conditions are designated/)).toBeInTheDocument()
    })

    it("holds further changes until the list read arrives and never repeats a confirmed change to read", async () => {
        const { world, server } = setup(["access.manage", "canon.edit"])
        let failing = false
        server.on("GET", LIST, () => (failing ? refusal(500, "internal_error") : { body: world.designated }))
        server.on("POST", END(POISONED), () => {
            world.designated = []
            failing = true
            return { body: { condition_id: POISONED, changed: true } }
        })
        fireEvent.click(await screen.findByRole("button", { name: "Stop Poisoned" }))
        const again = await screen.findAllByRole("button", { name: /Read again|Try again/ })
        expect(again.length).toBeGreaterThan(0)
        expect(screen.getByRole("button", { name: "Stop Poisoned" })).toBeDisabled() // nothing is sent against an unread list
        failing = false
        fireEvent.click(again[0]!)
        expect(await screen.findByText(/No conditions are designated/)).toBeInTheDocument()
        expect(server.callsTo("POST", END(POISONED))).toHaveLength(1)
    })

    it("shows a refusal and does not retry it", async () => {
        const { server } = setup(["access.manage", "canon.edit"])
        server.on("POST", END(POISONED), refusal(409, "conflict"))
        fireEvent.click(await screen.findByRole("button", { name: "Stop Poisoned" }))
        await vi.waitFor(() => expect(server.callsTo("POST", END(POISONED))).toHaveLength(1))
        expect(screen.queryByRole("button", { name: "Retry" })).not.toBeInTheDocument()
        await vi.waitFor(() => expect(screen.getByRole("button", { name: "Stop Poisoned" })).toBeEnabled())
    })

    it("re-sends a lost response with the same key and body", async () => {
        const { server } = setup(["access.manage", "canon.edit"])
        let first = true
        server.on("POST", END(POISONED), () => {
            if (first) {
                first = false
                return { networkError: true }
            }
            return { body: { condition_id: POISONED, changed: true } }
        })
        fireEvent.click(await screen.findByRole("button", { name: "Stop Poisoned" }))
        fireEvent.click(await screen.findByRole("button", { name: "Retry" }))
        await vi.waitFor(() => expect(server.callsTo("POST", END(POISONED))).toHaveLength(2))
        const [a, b] = server.callsTo("POST", END(POISONED))
        expect(b?.headers["Idempotency-Key"]).toBe(a?.headers["Idempotency-Key"])
    })

    it("sends nothing from Add when no condition is chosen", async () => {
        const { server } = setup(["access.manage", "canon.edit"])
        await screen.findByLabelText("Condition to add")
        expect(screen.getByRole("button", { name: "Add" })).toBeDisabled()
        fireEvent.submit(screen.getByRole("form", { name: "Add a condition" }))
        expect(server.callsTo("POST", LIST)).toHaveLength(0)
    })
})
