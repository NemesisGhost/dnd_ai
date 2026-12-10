import { fireEvent, screen, within } from "@testing-library/react"
import { useParams } from "react-router"
import { afterEach, describe, expect, it, vi } from "vitest"
import { CharacterDetailPage } from "../../pages/CharacterDetailPage"
import { liveBody, publicBody } from "../../fixtures/publicCharacter"
import { installMockServer, renderAuthoringRoutes } from "../../test/authoringHarness"
import { CharacterBoundary } from "../CharacterBoundary"

// P15-C20-S02-T03: the controller's resource and condition controls in the Current state panel (PS1-PS5, PS7, PS8).

const READ = (id: string) => `/campaigns/c1/characters/${id}`
const RESOURCES = `${READ("pc-1")}/controller/resources`
const CONDITIONS = `${READ("pc-1")}/controller/conditions`
const REMOVE = (id: string) => `${READ("pc-1")}/controller/conditions/${id}/remove`
const DESIGNATED = "/campaigns/c1/self-manageable-conditions"

const KI = "00000000-0000-4000-8000-0000000000a1"
const RAGE = "00000000-0000-4000-8000-0000000000a2"
const POISONED = "00000000-0000-4000-8000-0000000000b1"
const PRONE = "00000000-0000-4000-8000-0000000000b2"
const BLINDED = "00000000-0000-4000-8000-0000000000b3"

const ALL = ["adjust_character_resource", "apply_character_condition", "remove_character_condition"]

interface World {
    ops: unknown
    resources: { resource_definition_id: string; resource_code: string; current_amount: number; maximum_amount: number }[]
    conditions: { condition_id: string; condition_code: string; source_description: string | null }[]
    designated: { condition_id: string; code: string; name: string }[]
}

function fresh(initial: Partial<World> = {}): World {
    return {
        ops: ALL,
        resources: [
            { resource_definition_id: KI, resource_code: "ki_points", current_amount: 3, maximum_amount: 4 },
            { resource_definition_id: RAGE, resource_code: "rage", current_amount: 1, maximum_amount: 2 },
        ],
        conditions: [
            { condition_id: POISONED, condition_code: "poisoned", source_description: null },
            { condition_id: BLINDED, condition_code: "blinded", source_description: null },
        ],
        designated: [
            { condition_id: POISONED, code: "poisoned", name: "Poisoned" },
            { condition_id: PRONE, code: "prone", name: "Prone" },
        ],
        ...initial,
    }
}

function body(world: World) {
    const read = liveBody("full", {
        character_id: "pc-1",
        resources: world.resources,
        conditions: world.conditions,
    }) as Record<string, unknown>
    if (world.ops !== undefined) read.controller_operations = world.ops
    return read
}

function Page() {
    const { campaignId, characterId } = useParams()
    return (
        <CharacterBoundary campaignId={campaignId!} characterId={characterId!}>
            {(character, live) => <CharacterDetailPage character={character} live={live} />}
        </CharacterBoundary>
    )
}

function setup(initial: Partial<World> = {}) {
    const world = fresh(initial)
    const server = installMockServer()
    server.on("GET", /^\/campaigns\/c1\/characters\/pc-\d$/, () => ({ body: body(world) }))
    server.on("GET", DESIGNATED, () => ({ body: world.designated }))
    renderAuthoringRoutes({
        initialEntry: "/app/c1/characters/pc-1",
        routes: [{ path: "/app/:campaignId/characters/:characterId", element: <Page /> }],
    })
    return { world, server }
}

const live = () => screen.getByTestId("authoring-announcer")
const ready = () => screen.findByRole("heading", { name: "Current state" })
const refusal = (status: number, code: string) => ({
    status,
    body: { error: { code, message: "m", correlation_id: "x" } },
})

afterEach(() => {
    vi.unstubAllGlobals()
})

describe("controller resource controls", () => {
    // PS1
    it.each([
        ["the code is listed", ["adjust_character_resource"], true],
        ["only other codes are listed", ["adjust_hit_points", "apply_character_condition"], false],
        ["no operations", [], false],
        ["no field at all", undefined, false],
        ["a field that is not a list", "adjust_character_resource", false],
    ])("offers Spend and Recover only when %s", async (_label, ops, offered) => {
        const { server } = setup({ ops })
        await ready()
        expect(screen.queryByRole("button", { name: "Spend Ki Points" }) !== null).toBe(offered)
        expect(screen.queryByRole("button", { name: "Recover Rage" }) !== null).toBe(offered)
        expect(server.calls.filter((call) => call.method !== "GET")).toHaveLength(0)
    })

    it("renders nothing for the public tier, even when the body names the code", async () => {
        const server = installMockServer()
        server.on("GET", READ("pc-1"), { body: publicBody({ controller_operations: ALL }) })
        renderAuthoringRoutes({
            initialEntry: "/app/c1/characters/pc-1",
            routes: [{ path: "/app/:campaignId/characters/:characterId", element: <Page /> }],
        })
        expect(await screen.findByText("Aldric")).toBeInTheDocument()
        expect(screen.queryByRole("button", { name: /Spend|Recover|Remove|Apply/ })).not.toBeInTheDocument()
    })

    it("offers nothing for a row whose definition id the read did not carry", async () => {
        setup({ resources: [{ resource_definition_id: undefined as unknown as string, resource_code: "ki_points", current_amount: 3, maximum_amount: 4 }] })
        await ready()
        expect(screen.queryByRole("button", { name: /Spend/ })).not.toBeInTheDocument()
    })

    // PS2
    it("sends a negative delta for Spend and a positive one for Recover, each with the definition id", async () => {
        const { world, server } = setup()
        server.on("POST", RESOURCES, (call) => {
            const sent = call.body as { resource_definition_id: string; delta: number }
            const row = world.resources.find((r) => r.resource_definition_id === sent.resource_definition_id)!
            const previous = row.current_amount
            row.current_amount = previous + sent.delta
            return { body: { event_id: "e", previous_amount: previous, new_amount: row.current_amount, changed: true } }
        })
        await ready()
        fireEvent.change(screen.getByLabelText("Amount of Ki Points"), { target: { value: "2" } })
        fireEvent.click(screen.getByRole("button", { name: "Spend Ki Points" }))
        await vi.waitFor(() => expect(live()).toHaveTextContent("Ki Points 1 of 4."))
        fireEvent.change(screen.getByLabelText("Amount of Rage"), { target: { value: "1" } })
        fireEvent.click(screen.getByRole("button", { name: "Recover Rage" }))
        await vi.waitFor(() => expect(live()).toHaveTextContent("Rage 2 of 2."))
        const [spend, recover] = server.callsTo("POST", RESOURCES)
        expect(spend?.body).toEqual({ resource_definition_id: KI, delta: -2 })
        expect(recover?.body).toEqual({ resource_definition_id: RAGE, delta: 1 })
        expect(spend?.headers["Idempotency-Key"]).toMatch(/\S/)
        expect(spend?.headers["Idempotency-Key"]).not.toBe(recover?.headers["Idempotency-Key"])
    })

    // PS3
    it.each([
        ["Spend", "Spend Ki Points", "Not enough left."],
        ["Recover", "Recover Ki Points", "Already at the maximum."],
    ])("says so on a refused %s, reads once and never retries it", async (_label, button, text) => {
        const { world, server } = setup()
        server.on("POST", RESOURCES, () => {
            world.resources[0]!.current_amount = 0 // someone else changed it
            return refusal(400, "resource_out_of_bounds")
        })
        await ready()
        const before = server.callsTo("GET", READ("pc-1")).length
        fireEvent.change(screen.getByLabelText("Amount of Ki Points"), { target: { value: "9" } })
        fireEvent.click(screen.getByRole("button", { name: button }))
        expect(await screen.findByText(text)).toBeInTheDocument()
        expect(server.callsTo("GET", READ("pc-1")).length).toBe(before + 1)
        expect(server.callsTo("POST", RESOURCES)).toHaveLength(1)
        expect(screen.queryByRole("button", { name: "Retry" })).not.toBeInTheDocument()
    })

    it("drops the row when the campaign no longer tracks it (a 404 reads again)", async () => {
        const { world, server } = setup()
        server.on("POST", RESOURCES, () => {
            world.resources = world.resources.filter((r) => r.resource_definition_id !== KI)
            return refusal(404, "not_found")
        })
        await ready()
        fireEvent.change(screen.getByLabelText("Amount of Ki Points"), { target: { value: "1" } })
        fireEvent.click(screen.getByRole("button", { name: "Spend Ki Points" }))
        await vi.waitFor(() => expect(screen.queryByRole("button", { name: "Spend Ki Points" })).not.toBeInTheDocument())
        expect(screen.getByRole("button", { name: "Spend Rage" })).toBeInTheDocument()
        expect(screen.getByText("You no longer control this character here.")).toBeInTheDocument()
    })

    // PS7
    it("holds the controls until the read that follows a change arrives", async () => {
        const { world, server } = setup()
        let release!: () => void
        const gate = new Promise<void>((resolve) => (release = resolve))
        let hold = false
        server.on("GET", /^\/campaigns\/c1\/characters\/pc-\d$/, async () => {
            if (hold) await gate
            return { body: body(world) }
        })
        server.on("POST", RESOURCES, () => {
            world.resources[0]!.current_amount = 2
            hold = true
            return { body: { event_id: "e", previous_amount: 3, new_amount: 2, changed: true } }
        })
        await ready()
        fireEvent.change(screen.getByLabelText("Amount of Ki Points"), { target: { value: "1" } })
        fireEvent.click(screen.getByRole("button", { name: "Spend Ki Points" }))
        await vi.waitFor(() => expect(screen.getByRole("button", { name: "Spend Ki Points" })).toBeDisabled())
        expect(screen.getByRole("button", { name: "Recover Rage" })).toBeDisabled()
        release()
        await vi.waitFor(() => expect(screen.getByRole("button", { name: "Spend Ki Points" })).toBeEnabled())
        expect(server.callsTo("POST", RESOURCES)).toHaveLength(1)
    })

    it("re-sends a lost response with the same key and body", async () => {
        const { server } = setup()
        let first = true
        server.on("POST", RESOURCES, () => {
            if (first) {
                first = false
                return { networkError: true }
            }
            return { body: { event_id: "e", previous_amount: 3, new_amount: 2, changed: true } }
        })
        await ready()
        fireEvent.change(screen.getByLabelText("Amount of Ki Points"), { target: { value: "1" } })
        fireEvent.click(screen.getByRole("button", { name: "Spend Ki Points" }))
        fireEvent.click(await screen.findByRole("button", { name: "Retry" }))
        await vi.waitFor(() => expect(server.callsTo("POST", RESOURCES)).toHaveLength(2))
        const [a, b] = server.callsTo("POST", RESOURCES)
        expect(b?.body).toEqual(a?.body)
        expect(b?.headers["Idempotency-Key"]).toBe(a?.headers["Idempotency-Key"])
    })

    // PS8
    it.each([["", "a blank"], ["0", "zero"], ["-3", "a negative"], ["2.5", "a fraction"], ["10001", "too large"], ["abc", "text"]])(
        "does not send %j (%s)",
        async (value) => {
            const { server } = setup()
            await ready()
            fireEvent.change(screen.getByLabelText("Amount of Ki Points"), { target: { value } })
            fireEvent.click(screen.getByRole("button", { name: "Spend Ki Points" }))
            expect(await screen.findByText("Enter a whole number from 1 to 10000.")).toBeInTheDocument()
            expect(server.callsTo("POST", RESOURCES)).toHaveLength(0)
        },
    )

    it("does not choose Spend or Recover when Enter is pressed", async () => {
        const { server } = setup()
        await ready()
        fireEvent.change(screen.getByLabelText("Amount of Ki Points"), { target: { value: "1" } })
        fireEvent.submit(screen.getByRole("form", { name: "Change Ki Points" }))
        expect(await screen.findByText("Choose Spend or Recover.")).toBeInTheDocument()
        expect(server.callsTo("POST", RESOURCES)).toHaveLength(0)
    })
})

describe("controller condition controls", () => {
    // PS4
    it("offers Remove only on applied designated conditions and Apply only designated, not-applied ones", async () => {
        setup()
        await ready()
        // Poisoned is applied and designated; Blinded is applied but not designated; Prone is designated, not applied.
        expect(await screen.findByRole("button", { name: "Remove Poisoned" })).toBeInTheDocument()
        expect(screen.queryByRole("button", { name: "Remove Blinded" })).not.toBeInTheDocument()
        const select = screen.getByLabelText("Condition")
        const labels = within(select).getAllByRole("option").map((o) => o.textContent)
        expect(labels).toEqual(["Choose a condition", "Prone"])
    })

    it("says nothing about conditions when none is designated", async () => {
        const { server } = setup({ designated: [] })
        await ready()
        await vi.waitFor(() => expect(server.callsTo("GET", DESIGNATED)).toHaveLength(1))
        expect(screen.queryByRole("button", { name: /Remove|Apply/ })).not.toBeInTheDocument()
        expect(screen.queryByRole("form", { name: "Apply a condition" })).not.toBeInTheDocument()
        expect(screen.queryByText(/self-manageable/)).not.toBeInTheDocument()
    })

    // PS1
    it.each([
        ["only apply", ["apply_character_condition"], false, true],
        ["only remove", ["remove_character_condition"], true, false],
        ["neither", ["adjust_character_resource"], false, false],
        ["no field", undefined, false, false],
    ])("offers %s", async (_label, ops, remove, apply) => {
        const { server } = setup({ ops })
        await ready()
        await vi.waitFor(() => expect(server.calls.length).toBeGreaterThan(0))
        if (remove || apply) await screen.findByRole("heading", { name: remove ? "Remove a condition" : "Apply a condition" })
        expect(screen.queryByRole("button", { name: "Remove Poisoned" }) !== null).toBe(remove)
        expect(screen.queryByRole("form", { name: "Apply a condition" }) !== null).toBe(apply)
        // A character whose read lists no condition code never reads the designation list.
        if (!remove && !apply) expect(server.callsTo("GET", DESIGNATED)).toHaveLength(0)
    })

    it("applies the chosen condition with only its id and reads the list and the character again", async () => {
        const { world, server } = setup()
        server.on("POST", CONDITIONS, (call) => {
            const sent = call.body as { condition_id: string }
            world.conditions.push({ condition_id: sent.condition_id, condition_code: "prone", source_description: null })
            return { body: { event_id: "e", changed: true } }
        })
        await ready()
        await screen.findByRole("form", { name: "Apply a condition" })
        const reads = server.callsTo("GET", READ("pc-1")).length
        const lists = server.callsTo("GET", DESIGNATED).length
        fireEvent.change(screen.getByLabelText("Condition"), { target: { value: PRONE } })
        fireEvent.click(screen.getByRole("button", { name: "Apply condition" }))
        await vi.waitFor(() => expect(live()).toHaveTextContent("Prone applied."))
        expect(server.callsTo("POST", CONDITIONS)[0]?.body).toEqual({ condition_id: PRONE })
        expect(server.callsTo("GET", READ("pc-1")).length).toBe(reads + 1)
        expect(server.callsTo("GET", DESIGNATED).length).toBe(lists + 1)
        // Prone is now applied, so it is offered for Remove and no longer for Apply.
        expect(await screen.findByRole("button", { name: "Remove Prone" })).toBeInTheDocument()
        expect(screen.queryByRole("form", { name: "Apply a condition" })).not.toBeInTheDocument()
    })

    it("removes through the condition's own path with an empty body", async () => {
        const { world, server } = setup()
        server.on("POST", REMOVE(POISONED), () => {
            world.conditions = world.conditions.filter((c) => c.condition_id !== POISONED)
            return { body: { event_id: "e", changed: true } }
        })
        await ready()
        fireEvent.click(await screen.findByRole("button", { name: "Remove Poisoned" }))
        await vi.waitFor(() => expect(live()).toHaveTextContent("Poisoned removed."))
        expect(server.callsTo("POST", REMOVE(POISONED))[0]?.body).toEqual({})
        await vi.waitFor(() => expect(screen.queryByRole("button", { name: "Remove Poisoned" })).not.toBeInTheDocument())
    })

    // PS5
    it("says the condition is no longer manageable, reads the list and the character, and drops the control", async () => {
        const { world, server } = setup()
        server.on("POST", REMOVE(POISONED), () => {
            world.designated = world.designated.filter((d) => d.condition_id !== POISONED)
            return refusal(403, "condition_not_self_manageable")
        })
        await ready()
        const reads = server.callsTo("GET", READ("pc-1")).length
        const lists = server.callsTo("GET", DESIGNATED).length
        fireEvent.click(await screen.findByRole("button", { name: "Remove Poisoned" }))
        expect(await screen.findByText("This condition is no longer self-manageable here.")).toBeInTheDocument()
        expect(server.callsTo("GET", READ("pc-1")).length).toBe(reads + 1)
        expect(server.callsTo("GET", DESIGNATED).length).toBe(lists + 1)
        await vi.waitFor(() => expect(screen.queryByRole("button", { name: "Remove Poisoned" })).not.toBeInTheDocument())
        expect(server.callsTo("POST", REMOVE(POISONED))).toHaveLength(1)
        expect(screen.queryByRole("button", { name: "Retry" })).not.toBeInTheDocument()
    })

    it("holds further changes when the refusal's read could not complete, until a read works", async () => {
        const { world, server } = setup()
        let failing = false
        server.on("GET", DESIGNATED, () => (failing ? refusal(500, "internal_error") : { body: world.designated }))
        server.on("POST", REMOVE(POISONED), () => {
            failing = true
            return refusal(403, "condition_not_self_manageable")
        })
        await ready()
        fireEvent.click(await screen.findByRole("button", { name: "Remove Poisoned" }))
        const again = await screen.findByRole("button", { name: "Read again" })
        expect(screen.getByRole("button", { name: "Remove Poisoned" })).toBeDisabled()
        failing = false
        fireEvent.click(again)
        await vi.waitFor(() => expect(screen.getByRole("button", { name: "Remove Poisoned" })).toBeEnabled())
        expect(server.callsTo("POST", REMOVE(POISONED))).toHaveLength(1)
    })

    // PS7
    it("re-sends a lost removal with the same key", async () => {
        const { server } = setup()
        let first = true
        server.on("POST", REMOVE(POISONED), () => {
            if (first) {
                first = false
                return { networkError: true }
            }
            return { body: { event_id: "e", changed: true } }
        })
        await ready()
        fireEvent.click(await screen.findByRole("button", { name: "Remove Poisoned" }))
        fireEvent.click(await screen.findByRole("button", { name: "Retry" }))
        await vi.waitFor(() => expect(server.callsTo("POST", REMOVE(POISONED))).toHaveLength(2))
        const [a, b] = server.callsTo("POST", REMOVE(POISONED))
        expect(b?.headers["Idempotency-Key"]).toBe(a?.headers["Idempotency-Key"])
    })

    it("sends nothing when no condition is chosen", async () => {
        const { server } = setup()
        await ready()
        await screen.findByRole("form", { name: "Apply a condition" })
        expect(screen.getByRole("button", { name: "Apply condition" })).toBeDisabled()
        fireEvent.submit(screen.getByRole("form", { name: "Apply a condition" }))
        expect(server.callsTo("POST", CONDITIONS)).toHaveLength(0)
    })
})
