import { act, fireEvent, screen, waitFor, within } from "@testing-library/react"
import { afterEach, describe, expect, it, vi } from "vitest"
import { AUTHORING, questView, setupQuestWorkspace } from "../../test/questWorkspaceHarness"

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
})
