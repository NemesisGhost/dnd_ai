import { act, fireEvent, screen, waitFor, within } from "@testing-library/react"
import { afterEach, describe, expect, it, vi } from "vitest"
import { AUTHORING, RUNTIME, questView, setupQuestWorkspace } from "../../test/questWorkspaceHarness"

// F-C22-043: a save the server has confirmed is not "unsent input" while the quest is read back.

afterEach(() => {
    vi.unstubAllGlobals()
})

const QUEST = `${AUTHORING}/q1`
const GUARD = { name: "Discard unsaved input?" }

// Confirms the command at once and holds every later read of the quest.
function holdReadBack(ctx: ReturnType<typeof setupQuestWorkspace>, path: string) {
    let release: () => void = () => {}
    const gate = new Promise<void>((resolve) => (release = resolve))
    ctx.server.on("POST", path, () => {
        const answer = ctx.commit()
        ctx.server.on("GET", QUEST, async () => {
            await gate
            return { body: answer.body }
        })
        return answer
    })
    return () => release()
}

const leave = (ctx: ReturnType<typeof setupQuestWorkspace>) => act(() => ctx.router.navigate("/app/c1/quests"))
const sent = async (ctx: ReturnType<typeof setupQuestWorkspace>, path: string) => {
    await waitFor(() => expect(ctx.server.callsTo("POST", path)).toHaveLength(1))
    await waitFor(() => expect(ctx.server.callsTo("GET", QUEST).length).toBeGreaterThan(1))
    // The read goes out in the same tick as the confirmation; let the page render it before leaving.
    await act(async () => {})
}

describe("leaving a quest while a confirmed save is read back", () => {
    it("asks nothing after a details save", async () => {
        const ctx = setupQuestWorkspace({ view: questView(), section: "details" })
        const release = holdReadBack(ctx, `${QUEST}/update`)
        fireEvent.change(await screen.findByRole("textbox", { name: /^Name/ }), { target: { value: "The Found Amulet" } })
        fireEvent.click(screen.getByRole("button", { name: "Save details" }))
        await sent(ctx, `${QUEST}/update`)
        await leave(ctx)
        expect(await screen.findByText("Quests list page")).toBeInTheDocument()
        expect(screen.queryByRole("dialog", GUARD)).toBeNull()
        release()
    })

    it("still asks about details typed while the save is read back", async () => {
        const ctx = setupQuestWorkspace({ view: questView(), section: "details" })
        const release = holdReadBack(ctx, `${QUEST}/update`)
        const name = await screen.findByRole("textbox", { name: /^Name/ })
        fireEvent.change(name, { target: { value: "The Found Amulet" } })
        fireEvent.click(screen.getByRole("button", { name: "Save details" }))
        await sent(ctx, `${QUEST}/update`)
        fireEvent.change(screen.getByRole("textbox", { name: /^Name/ }), { target: { value: "Typed since" } })
        await leave(ctx)
        expect(await screen.findByRole("dialog", GUARD)).toHaveTextContent("quest details")
        release()
    })

    it("asks nothing after a stage save", async () => {
        const ctx = setupQuestWorkspace()
        const release = holdReadBack(ctx, `${QUEST}/stages/s1/update`)
        fireEvent.click(await screen.findByRole("button", { name: "Expand all" }))
        fireEvent.click(await screen.findByRole("button", { name: "Edit stage Opening" }))
        const form = screen.getByRole("form", { name: "Edit stage" })
        fireEvent.change(within(form).getByRole("textbox", { name: /Stage name/ }), { target: { value: "Opening act" } })
        fireEvent.click(within(form).getByRole("button", { name: "Save stage" }))
        await sent(ctx, `${QUEST}/stages/s1/update`)
        await leave(ctx)
        expect(await screen.findByText("Quests list page")).toBeInTheDocument()
        expect(screen.queryByRole("dialog", GUARD)).toBeNull()
        release()
    })

    const passes = async (ctx: ReturnType<typeof setupQuestWorkspace>) => {
        await leave(ctx)
        expect(await screen.findByText("Quests list page")).toBeInTheDocument()
        expect(screen.queryByRole("dialog", GUARD)).toBeNull()
    }

    it("asks nothing after a GM notes save", async () => {
        const ctx = setupQuestWorkspace({ view: questView(), section: "details" })
        const release = holdReadBack(ctx, `${QUEST}/update`)
        const notes = await screen.findByRole("textbox", { name: /Planning notes/ })
        fireEvent.change(notes, { target: { value: "New plan" } })
        fireEvent.click(screen.getByRole("button", { name: "Save notes" }))
        await sent(ctx, `${QUEST}/update`)
        await passes(ctx)
        release()
    })

    it("asks nothing after a GM notes save whose read-back failed, and still asks about text typed since", async () => {
        const ctx = setupQuestWorkspace({ view: questView(), section: "details" })
        ctx.server.on("POST", `${QUEST}/update`, () => {
            const answer = ctx.commit()
            ctx.server.on("GET", QUEST, { status: 500, body: {} })
            return answer
        })
        fireEvent.change(await screen.findByRole("textbox", { name: /Planning notes/ }), { target: { value: "New plan" } })
        fireEvent.click(screen.getByRole("button", { name: "Save notes" }))
        await sent(ctx, `${QUEST}/update`)
        fireEvent.change(screen.getByRole("textbox", { name: /Planning notes/ }), { target: { value: "Since" } })
        await leave(ctx)
        const dialog = await screen.findByRole("dialog", GUARD)
        expect(dialog).toHaveTextContent("GM notes")
        fireEvent.click(within(dialog).getByRole("button", { name: "Keep editing" }))
        fireEvent.change(screen.getByRole("textbox", { name: /Planning notes/ }), { target: { value: "New plan" } })
        await passes(ctx)
    })

    it("asks nothing after an outcome is added", async () => {
        const ctx = setupQuestWorkspace({ view: questView(), section: "outcomes" })
        const release = holdReadBack(ctx, `${QUEST}/outcomes`)
        const form = await screen.findByRole("form", { name: "Add an outcome" })
        fireEvent.change(within(form).getByRole("textbox", { name: /Code/ }), { target: { value: "lost" } })
        fireEvent.change(within(form).getByRole("textbox", { name: /Outcome name/ }), { target: { value: "Lost" } })
        fireEvent.click(within(form).getByRole("button", { name: "Add outcome" }))
        await sent(ctx, `${QUEST}/outcomes`)
        await passes(ctx)
        release()
    })

    it("asks nothing after an outcome edit", async () => {
        const ctx = setupQuestWorkspace({ view: questView(), section: "outcomes" })
        const release = holdReadBack(ctx, `${QUEST}/outcomes/out1/update`)
        fireEvent.click(await screen.findByRole("button", { name: "Edit Village saved" }))
        const form = screen.getByRole("form", { name: "Edit outcome Village saved" })
        fireEvent.change(within(form).getByRole("textbox", { name: /^Name/ }), { target: { value: "Village freed" } })
        fireEvent.click(within(form).getByRole("button", { name: "Save outcome" }))
        await sent(ctx, `${QUEST}/outcomes/out1/update`)
        await passes(ctx)
        release()
    })

    it("asks nothing after a quest action while progress is read back", async () => {
        const ctx = setupQuestWorkspace({ view: questView({ canon_status: "canon" }), section: "progress" })
        let release: () => void = () => {}
        const gate = new Promise<void>((resolve) => (release = resolve))
        ctx.server.on("POST", `${RUNTIME}/suspend`, () => {
            ctx.server.on("GET", `${RUNTIME}/progress`, async () => {
                await gate
                return { status: 500, body: {} }
            })
            return { body: { quest_id: "q1", event_id: "e1", previous_status: "active", status: "x", changed: true } }
        })
        fireEvent.click(await screen.findByRole("button", { name: "Suspend quest for Everyone" }))
        await waitFor(() => expect(ctx.server.callsTo("POST", `${RUNTIME}/suspend`)).toHaveLength(1))
        await act(async () => {})
        await passes(ctx)
        release()
    })

    it("says a details save whose answer was lost may not have been saved", async () => {
        const ctx = setupQuestWorkspace({ view: questView(), section: "details" })
        ctx.server.on("POST", `${QUEST}/update`, {
            status: 503,
            body: { error: { code: "service_unavailable", message: "m", correlation_id: "c" } },
        })
        fireEvent.change(await screen.findByRole("textbox", { name: /^Name/ }), { target: { value: "The Found Amulet" } })
        fireEvent.click(screen.getByRole("button", { name: "Save details" }))
        await waitFor(() => expect(ctx.server.callsTo("POST", `${QUEST}/update`)).toHaveLength(1))
        await screen.findByRole("button", { name: "Retry" })
        await leave(ctx)
        expect(await screen.findByRole("dialog", GUARD)).toHaveTextContent(
            "You have entered quest details. It may not have been saved.",
        )
    })

    it("says a stage save still awaiting its answer may not have been saved", async () => {
        const ctx = setupQuestWorkspace()
        ctx.server.on("POST", `${QUEST}/stages/s1/update`, () => new Promise<never>(() => {}))
        fireEvent.click(await screen.findByRole("button", { name: "Expand all" }))
        fireEvent.click(await screen.findByRole("button", { name: "Edit stage Opening" }))
        const form = screen.getByRole("form", { name: "Edit stage" })
        fireEvent.change(within(form).getByRole("textbox", { name: /Stage name/ }), { target: { value: "Opening act" } })
        fireEvent.click(within(form).getByRole("button", { name: "Save stage" }))
        await waitFor(() => expect(ctx.server.callsTo("POST", `${QUEST}/stages/s1/update`)).toHaveLength(1))
        await leave(ctx)
        expect(await screen.findByRole("dialog", GUARD)).toHaveTextContent("It may not have been saved.")
    })
})
