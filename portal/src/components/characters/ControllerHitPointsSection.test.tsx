import { act, fireEvent, screen, within } from "@testing-library/react"
import { afterEach, describe, expect, it, vi } from "vitest"
import { liveBody, publicBody } from "../../fixtures/publicCharacter"
import { installMockServer, renderAuthoringRoutes, TEST_CSRF } from "../../test/authoringHarness"
import type { MockResponse } from "../../test/authoringHarness"
import { CharacterDetailPage } from "../../pages/CharacterDetailPage"
import { CharacterBoundary } from "../CharacterBoundary"

const READ = (id: string) => `/campaigns/c1/characters/${id}`
const HP = (id: string) => `${READ(id)}/controller/hit-points`
const TEMP = (id: string) => `${READ(id)}/controller/temporary-hit-points`

interface World {
    current: number
    maximum: number
    temporary: number
    ops: unknown
}

const BOTH = ["adjust_hit_points", "set_temporary_hit_points"]

function body(world: World, id = "pc-1") {
    const read = liveBody("full", {
        character_id: id,
        current_hit_points: world.current,
        maximum_hit_points: world.maximum,
        temporary_hit_points: world.temporary,
    }) as Record<string, unknown>
    if (world.ops !== undefined) read.controller_operations = world.ops
    return read
}

function setup(initial: Partial<World> = {}, characterId = "pc-1") {
    const world: World = { current: 9, maximum: 12, temporary: 4, ops: BOTH, ...initial }
    const server = installMockServer()
    server.on("GET", /^\/campaigns\/c1\/characters\/pc-\d$/, (call) => ({
        body: body(world, call.path.split("/").at(-1)),
    }))
    const view = renderAuthoringRoutes({
        initialEntry: `/app/c1/characters/${characterId}`,
        routes: [
            {
                path: "/app/:campaignId/characters/:characterId",
                element: <Page />,
            },
        ],
    })
    return { world, server, ...view }
}

// The reader surface: the character read, the Current state panel and the section it carries.
import { useParams } from "react-router"
function Page() {
    const { campaignId, characterId } = useParams()
    return (
        <CharacterBoundary campaignId={campaignId!} characterId={characterId!}>
            {(character, live) => <CharacterDetailPage character={character} live={live} />}
        </CharacterBoundary>
    )
}

const live = () => screen.getByTestId("authoring-announcer")
const reads = (server: ReturnType<typeof setup>["server"], id = "pc-1") => server.callsTo("GET", READ(id)).length

async function ready() {
    await screen.findByRole("heading", { name: "Current state" })
}

// What the Current state panel shows for hit points (the meter's own text).
function shownHitPoints() {
    return screen.getByRole("meter", { name: "Hit points" }).getAttribute("aria-valuetext")
}

function amountField() {
    return screen.getByLabelText("Amount")
}

afterEach(() => {
    vi.unstubAllGlobals()
})

describe("ControllerHitPointsSection", () => {
    // P1
    describe("what is offered", () => {
        it.each([
            ["both operations", BOTH, true, true],
            ["only adjusting hit points", ["adjust_hit_points"], true, false],
            ["only temporary hit points", ["set_temporary_hit_points"], false, true],
            ["no operations", [], false, false],
            ["no field at all (an older server)", undefined, false, false],
            ["a field that is not a list", "adjust_hit_points", false, false],
            ["a code this portal does not know", ["roll_initiative"], false, false],
        ])("%s", async (_label, ops, adjust, temporary) => {
            const { server } = setup({ ops })
            await ready()
            expect(screen.queryByRole("form", { name: "Change hit points" }) !== null).toBe(adjust)
            expect(screen.queryByRole("form", { name: "Set temporary hit points" }) !== null).toBe(temporary)
            expect(screen.queryByText(/Damage does not reduce temporary hit points/) !== null).toBe(adjust)
            // Nothing explains another player's rights, and a read never sends a change.
            expect(server.calls.filter((call) => call.method !== "GET")).toHaveLength(0)
        })

        it("renders nothing for the public tier, even when the body names operations", async () => {
            const server = installMockServer()
            server.on("GET", READ("pc-1"), {
                body: publicBody({ controller_operations: BOTH }),
            })
            renderAuthoringRoutes({
                initialEntry: "/app/c1/characters/pc-1",
                routes: [{ path: "/app/:campaignId/characters/:characterId", element: <Page /> }],
            })
            expect(await screen.findByText("Aldric")).toBeInTheDocument()
            expect(screen.queryByRole("form")).not.toBeInTheDocument()
            expect(screen.queryByRole("button", { name: /Damage|Heal|Set temporary/ })).not.toBeInTheDocument()
        })
    })

    // P2
    describe("current hit points", () => {
        it("sends a negative delta for Damage and a positive one for Heal, to the controller route", async () => {
            const { world, server } = setup()
            server.on("POST", HP("pc-1"), (call) => {
                const delta = (call.body as { delta: number }).delta
                const next = Math.min(world.maximum, Math.max(0, world.current + delta))
                const result = { event_id: "e1", previous_hit_points: world.current, new_hit_points: next, changed: next !== world.current }
                world.current = next
                return { body: result }
            })
            await ready()
            fireEvent.change(amountField(), { target: { value: "8" } })
            fireEvent.click(screen.getByRole("button", { name: "Damage" }))
            await vi.waitFor(() => expect(live()).toHaveTextContent("Hit points 1 of 12."))
            const [damage] = server.callsTo("POST", HP("pc-1"))
            expect(damage?.body).toEqual({ delta: -8 })
            expect(damage?.headers["X-CSRF-Token"]).toBe(TEST_CSRF)
            expect(damage?.headers["Idempotency-Key"]).toMatch(/\S/)
            // The character was read again and shows the server's value; the amount was cleared.
            expect(reads(server)).toBe(2)
            await vi.waitFor(() => expect(shownHitPoints()).toBe("1 of 12 hit points"))
            expect(amountField()).toHaveValue("")

            fireEvent.change(amountField(), { target: { value: "5" } })
            fireEvent.click(screen.getByRole("button", { name: "Heal" }))
            await vi.waitFor(() => expect(live()).toHaveTextContent("Hit points 6 of 12."))
            expect(server.callsTo("POST", HP("pc-1"))[1]?.body).toEqual({ delta: 5 })
            // Only the signed delta is ever sent.
            expect(Object.keys(server.callsTo("POST", HP("pc-1"))[1]!.body as object)).toEqual(["delta"])
        })

        it("announces the server's actual result when it clamped the change", async () => {
            const { world, server } = setup({ current: 3 })
            server.on("POST", HP("pc-1"), () => {
                world.current = 0
                return { body: { event_id: "e1", previous_hit_points: 3, new_hit_points: 0, changed: true } }
            })
            await ready()
            fireEvent.change(amountField(), { target: { value: "8" } })
            fireEvent.click(screen.getByRole("button", { name: "Damage" }))
            await vi.waitFor(() => expect(live()).toHaveTextContent("Hit points 0 of 12. Hit points cannot go below 0."))
            // Nothing but the hit points was written: no other request left the page.
            expect(server.calls.filter((c) => c.method === "POST")).toHaveLength(1)

            server.on("POST", HP("pc-1"), () => ({
                body: { event_id: "e2", previous_hit_points: 10, new_hit_points: 12, changed: true },
            }))
            fireEvent.change(amountField(), { target: { value: "9" } })
            fireEvent.click(screen.getByRole("button", { name: "Heal" }))
            await vi.waitFor(() =>
                expect(live()).toHaveTextContent("Hit points 12 of 12. Hit points cannot go above the maximum."),
            )
        })

        it("says so when nothing changed", async () => {
            const { server } = setup()
            server.on("POST", HP("pc-1"), {
                body: { event_id: null, previous_hit_points: 9, new_hit_points: 9, changed: false },
            })
            await ready()
            fireEvent.change(amountField(), { target: { value: "3" } })
            fireEvent.click(screen.getByRole("button", { name: "Heal" }))
            await vi.waitFor(() => expect(live()).toHaveTextContent("Hit points unchanged at 9 of 12."))
        })
    })

    // P3
    describe("temporary hit points", () => {
        it("is prefilled from the read and sends the value with the expected value from that read", async () => {
            const { world, server } = setup({ temporary: 4 })
            server.on("POST", TEMP("pc-1"), (call) => {
                const next = (call.body as { temporary_hit_points: number }).temporary_hit_points
                const result = { event_id: "e1", previous_temporary_hit_points: world.temporary, new_temporary_hit_points: next, changed: true }
                world.temporary = next
                return { body: result }
            })
            await ready()
            const field = screen.getByLabelText("Temporary hit points")
            expect(field).toHaveValue("4")
            fireEvent.change(field, { target: { value: "9" } })
            fireEvent.click(screen.getByRole("button", { name: "Set temporary hit points" }))
            await vi.waitFor(() => expect(live()).toHaveTextContent("Temporary hit points set to 9."))
            expect(server.callsTo("POST", TEMP("pc-1"))[0]?.body).toEqual({
                temporary_hit_points: 9,
                expected_temporary_hit_points: 4,
            })
            // The fresh read is the new prefill, and zero clears (expected is the value that read showed).
            await vi.waitFor(() => expect(screen.getByLabelText("Temporary hit points")).toHaveValue("9"))
            fireEvent.change(screen.getByLabelText("Temporary hit points"), { target: { value: "0" } })
            fireEvent.click(screen.getByRole("button", { name: "Set temporary hit points" }))
            await vi.waitFor(() => expect(server.callsTo("POST", TEMP("pc-1"))).toHaveLength(2))
            expect(server.callsTo("POST", TEMP("pc-1"))[1]?.body).toEqual({
                temporary_hit_points: 0,
                expected_temporary_hit_points: 9,
            })
        })
    })

    // P4
    it("reads again on a stale refusal, keeps the typed value and never re-applies it by itself", async () => {
        const { world, server } = setup({ temporary: 4 })
        server.on("POST", TEMP("pc-1"), () => {
            world.temporary = 6 // someone else changed it
            return { status: 409, body: { error: { code: "stale_write", message: "m", correlation_id: "x" } } }
        })
        await ready()
        fireEvent.change(screen.getByLabelText("Temporary hit points"), { target: { value: "9" } })
        fireEvent.click(screen.getByRole("button", { name: "Set temporary hit points" }))
        expect(
            await screen.findByText("Temporary hit points changed since you last looked; the current value is shown."),
        ).toBeInTheDocument()
        expect(reads(server)).toBe(2)
        expect(screen.getByText("6")).toBeInTheDocument() // the fresh value is shown in the panel
        expect(screen.getByLabelText("Temporary hit points")).toHaveValue("9") // the typed value is kept
        expect(server.callsTo("POST", TEMP("pc-1"))).toHaveLength(1) // nothing was applied against fresh state
        // A deliberate resubmission sends the expected value of the fresh read.
        server.on("POST", TEMP("pc-1"), {
            body: { event_id: "e", previous_temporary_hit_points: 6, new_temporary_hit_points: 9, changed: true },
        })
        fireEvent.click(screen.getByRole("button", { name: "Set temporary hit points" }))
        await vi.waitFor(() => expect(server.callsTo("POST", TEMP("pc-1"))).toHaveLength(2))
        expect(server.callsTo("POST", TEMP("pc-1"))[1]?.body).toEqual({
            temporary_hit_points: 9,
            expected_temporary_hit_points: 6,
        })
    })

    // P5
    describe("control lost", () => {
        it.each([
            ["a 403 controller_operation_denied", 403, "controller_operation_denied"],
            ["a 404", 404, "not_found"],
        ])("%s shows the message, reads again and removes the controls the read no longer offers", async (_l, status, code) => {
            const { world, server } = setup()
            server.on("POST", HP("pc-1"), () => {
                world.ops = [] // the revocation is what the next read says
                return { status, body: { error: { code, message: "m", correlation_id: "x" } } }
            })
            await ready()
            fireEvent.change(amountField(), { target: { value: "2" } })
            fireEvent.click(screen.getByRole("button", { name: "Damage" }))
            await vi.waitFor(() => expect(reads(server)).toBe(2))
            await vi.waitFor(() => expect(screen.queryByRole("form", { name: "Change hit points" })).not.toBeInTheDocument())
            expect(screen.queryByRole("form", { name: "Set temporary hit points" })).not.toBeInTheDocument()
            expect(server.callsTo("POST", HP("pc-1"))).toHaveLength(1) // a confirmed refusal is not retried
        })

        it("shows the message while the controls remain when the read still offers them", async () => {
            const { server } = setup()
            server.on("POST", HP("pc-1"), {
                status: 403,
                body: { error: { code: "controller_operation_denied", message: "m", correlation_id: "x" } },
            })
            await ready()
            fireEvent.change(amountField(), { target: { value: "2" } })
            fireEvent.click(screen.getByRole("button", { name: "Damage" }))
            expect(await screen.findByText("You no longer control this character here.")).toBeInTheDocument()
            expect(reads(server)).toBe(2)
            expect(screen.getByRole("button", { name: "Damage" })).toBeEnabled()
        })

        it("holds further changes, and only reads again, when the re-read after a refusal fails", async () => {
            const { world, server } = setup()
            let readFails = false
            server.on("GET", READ("pc-1"), () => (readFails ? { status: 500, body: {} } : { body: body(world) }))
            server.on("POST", HP("pc-1"), () => {
                readFails = true
                return { status: 403, body: { error: { code: "controller_operation_denied", message: "m", correlation_id: "x" } } }
            })
            await ready()
            fireEvent.change(amountField(), { target: { value: "2" } })
            fireEvent.click(screen.getByRole("button", { name: "Damage" }))
            expect(await screen.findByText(/changes are held/)).toBeInTheDocument()
            expect(screen.getByRole("button", { name: "Damage" })).toBeDisabled()
            expect(screen.getByRole("button", { name: "Heal" })).toBeDisabled()
            readFails = false
            fireEvent.click(screen.getByRole("button", { name: "Read the character again" }))
            await vi.waitFor(() => expect(screen.getByRole("button", { name: "Damage" })).toBeEnabled())
            expect(server.callsTo("POST", HP("pc-1"))).toHaveLength(1) // reading never became a write
        })
    })

    // P6
    it.each([
        ["character_state_not_initialized", "This character has no starting hit points in this campaign yet; ask your GM."],
        ["clock_required", "This campaign has no current time yet; ask your GM."],
    ])("%s is explained and not retried", async (code, message) => {
        const { server } = setup()
        server.on("POST", HP("pc-1"), {
            status: 409,
            body: { error: { code, message: "m", correlation_id: "x" } },
        })
        await ready()
        fireEvent.change(amountField(), { target: { value: "2" } })
        fireEvent.click(screen.getByRole("button", { name: "Damage" }))
        expect(await screen.findByText(message)).toBeInTheDocument()
        expect(screen.queryByRole("button", { name: "Retry" })).not.toBeInTheDocument()
        expect(server.callsTo("POST", HP("pc-1"))).toHaveLength(1)
    })

    // P7
    it("is busy while the change is pending and until the re-read completes, and holds a second change", async () => {
        const { world, server } = setup()
        let release!: () => void
        const gate = new Promise<void>((resolve) => (release = resolve))
        let releaseRead!: () => void
        const readGate = new Promise<void>((resolve) => (releaseRead = resolve))
        let holdRead = false
        server.on("GET", READ("pc-1"), async () => {
            if (holdRead) await readGate
            return { body: body(world) }
        })
        server.on("POST", HP("pc-1"), async (): Promise<MockResponse> => {
            await gate
            world.current = 5
            holdRead = true
            return { body: { event_id: "e", previous_hit_points: 9, new_hit_points: 5, changed: true } }
        })
        await ready()
        fireEvent.change(amountField(), { target: { value: "4" } })
        fireEvent.click(screen.getByRole("button", { name: "Damage" }))
        await vi.waitFor(() => expect(screen.getByRole("button", { name: "Damage" })).toBeDisabled())
        expect(screen.getByRole("button", { name: "Heal" })).toBeDisabled()
        expect(screen.getByRole("button", { name: "Set temporary hit points" })).toBeDisabled()
        fireEvent.click(screen.getByRole("button", { name: "Heal" }))
        fireEvent.submit(screen.getByRole("form", { name: "Set temporary hit points" }))
        await act(async () => release())
        // The POST is confirmed but the character is not read yet: still held, still showing the old numbers.
        await vi.waitFor(() => expect(reads(server)).toBe(2))
        expect(screen.getByRole("button", { name: "Damage" })).toBeDisabled()
        expect(shownHitPoints()).toBe("9 of 12 hit points")
        await act(async () => releaseRead())
        await vi.waitFor(() => expect(shownHitPoints()).toBe("5 of 12 hit points"))
        await vi.waitFor(() => expect(screen.getByRole("button", { name: "Damage" })).toBeEnabled())
        expect(server.calls.filter((c) => c.method === "POST")).toHaveLength(1) // the held attempts sent nothing
    })

    it("keeps holding changes when the re-read after a confirmed change fails, and a read (never the write) recovers", async () => {
        const { world, server } = setup()
        let readFails = false
        server.on("GET", READ("pc-1"), () => (readFails ? { status: 500, body: {} } : { body: body(world) }))
        server.on("POST", HP("pc-1"), () => {
            world.current = 5
            readFails = true
            return { body: { event_id: "e", previous_hit_points: 9, new_hit_points: 5, changed: true } }
        })
        await ready()
        fireEvent.change(amountField(), { target: { value: "4" } })
        fireEvent.click(screen.getByRole("button", { name: "Damage" }))
        await vi.waitFor(() => expect(reads(server)).toBe(2))
        await vi.waitFor(() => expect(screen.getByRole("button", { name: "Damage" })).toBeDisabled())
        expect(screen.getByRole("button", { name: "Heal" })).toBeDisabled()
        expect(shownHitPoints()).toBe("9 of 12 hit points") // the numbers before the change; nothing typed against them
        expect(live()).not.toHaveTextContent("Hit points 5 of 12")
        readFails = false
        fireEvent.click(await screen.findByRole("button", { name: "Read the character again" }))
        await vi.waitFor(() => expect(shownHitPoints()).toBe("5 of 12 hit points"))
        await vi.waitFor(() => expect(screen.getByRole("button", { name: "Damage" })).toBeEnabled())
        await vi.waitFor(() => expect(live()).toHaveTextContent("Hit points 5 of 12."))
        expect(server.callsTo("POST", HP("pc-1"))).toHaveLength(1)
    })

    // P8
    describe("retries", () => {
        it("re-sends an unresolved attempt with the same key and body", async () => {
            const { server } = setup()
            let first = true
            server.on("POST", HP("pc-1"), () => {
                if (first) {
                    first = false
                    return { networkError: true }
                }
                return { body: { event_id: "e", previous_hit_points: 9, new_hit_points: 7, changed: true } }
            })
            await ready()
            fireEvent.change(amountField(), { target: { value: "2" } })
            fireEvent.click(screen.getByRole("button", { name: "Damage" }))
            fireEvent.click(await screen.findByRole("button", { name: "Retry" }))
            await vi.waitFor(() => expect(server.callsTo("POST", HP("pc-1"))).toHaveLength(2))
            const [a, b] = server.callsTo("POST", HP("pc-1"))
            expect(b?.body).toEqual(a?.body)
            expect(b?.headers["Idempotency-Key"]).toBe(a?.headers["Idempotency-Key"])
            await vi.waitFor(() => expect(live()).toHaveTextContent("Hit points 7 of 12."))
        })

        it("does not offer to retry a confirmed refusal, and a new body gets a new key", async () => {
            const { server } = setup()
            server.on("POST", HP("pc-1"), {
                status: 422,
                body: { error: { code: "validation_failed", message: "m", correlation_id: "x" } },
            })
            await ready()
            fireEvent.change(amountField(), { target: { value: "2" } })
            fireEvent.click(screen.getByRole("button", { name: "Damage" }))
            await vi.waitFor(() => expect(server.callsTo("POST", HP("pc-1"))).toHaveLength(1))
            await vi.waitFor(() => expect(screen.getByRole("button", { name: "Damage" })).toBeEnabled())
            expect(screen.queryByRole("button", { name: "Retry" })).not.toBeInTheDocument()
            fireEvent.change(amountField(), { target: { value: "3" } })
            fireEvent.click(screen.getByRole("button", { name: "Damage" }))
            await vi.waitFor(() => expect(server.callsTo("POST", HP("pc-1"))).toHaveLength(2))
            const [a, b] = server.callsTo("POST", HP("pc-1"))
            expect(b?.headers["Idempotency-Key"]).not.toBe(a?.headers["Idempotency-Key"])
        })
    })

    // P9
    describe("input and keyboard", () => {
        it.each(["", "0", "-3", "1.5", "abc", "10001", " "])("rejects the amount %j without a request", async (value) => {
            const { server } = setup()
            await ready()
            fireEvent.change(amountField(), { target: { value } })
            fireEvent.click(screen.getByRole("button", { name: "Heal" }))
            expect(await screen.findByText("Enter a whole number from 1 to 10000.")).toBeInTheDocument()
            expect(amountField()).toBeInvalid()
            expect(server.calls.filter((c) => c.method === "POST")).toHaveLength(0)
        })

        it.each(["", "-1", "1.5", "x", "10001"])("rejects temporary hit points %j without a request", async (value) => {
            const { server } = setup()
            await ready()
            fireEvent.change(screen.getByLabelText("Temporary hit points"), { target: { value } })
            fireEvent.click(screen.getByRole("button", { name: "Set temporary hit points" }))
            expect(await screen.findByText("Enter a whole number from 0 to 10000.")).toBeInTheDocument()
            expect(server.calls.filter((c) => c.method === "POST")).toHaveLength(0)
        })

        it("has labelled fields, never chooses Damage or Heal for Enter, and submits temporary hit points by form", async () => {
            const { server } = setup()
            server.on("POST", TEMP("pc-1"), {
                body: { event_id: "e", previous_temporary_hit_points: 4, new_temporary_hit_points: 10000, changed: true },
            })
            await ready()
            const adjust = screen.getByRole("form", { name: "Change hit points" })
            expect(within(adjust).getByRole("textbox", { name: "Amount" })).toBeInTheDocument()
            expect(within(adjust).getByRole("button", { name: "Damage" })).toBeInTheDocument()
            fireEvent.change(amountField(), { target: { value: "3" } })
            fireEvent.submit(adjust) // Enter in the field
            expect(await screen.findByText("Choose Damage or Heal.")).toBeInTheDocument()
            expect(server.calls.filter((c) => c.method === "POST")).toHaveLength(0)

            const temporary = screen.getByRole("form", { name: "Set temporary hit points" })
            fireEvent.change(within(temporary).getByRole("textbox", { name: "Temporary hit points" }), {
                target: { value: "10000" },
            })
            fireEvent.submit(temporary)
            await vi.waitFor(() => expect(server.callsTo("POST", TEMP("pc-1"))).toHaveLength(1))
            expect(server.callsTo("POST", TEMP("pc-1"))[0]?.body).toEqual({
                temporary_hit_points: 10000,
                expected_temporary_hit_points: 4,
            })
        })
    })

    // The page moved on while a change was in flight.
    it("never lets the answer for the previous character touch the new page", async () => {
        const { world, server, router } = setup()
        let release!: () => void
        const gate = new Promise<void>((resolve) => (release = resolve))
        server.on("POST", HP("pc-1"), async () => {
            await gate
            return { body: { event_id: "e", previous_hit_points: 9, new_hit_points: 1, changed: true } }
        })
        await ready()
        fireEvent.change(amountField(), { target: { value: "8" } })
        fireEvent.click(screen.getByRole("button", { name: "Damage" }))
        await vi.waitFor(() => expect(screen.getByRole("button", { name: "Damage" })).toBeDisabled())
        await act(async () => {
            await router.navigate("/app/c1/characters/pc-2")
        })
        await screen.findByRole("heading", { name: "Current state" })
        expect(world.current).toBe(9)
        await act(async () => release())
        await new Promise((resolve) => setTimeout(resolve, 20))
        expect(live()).not.toHaveTextContent("Hit points 1 of 12")
        expect(screen.getByRole("button", { name: "Damage" })).toBeEnabled()
        expect(reads(server, "pc-1")).toBe(1) // no re-read for the character that was left
    })
})
