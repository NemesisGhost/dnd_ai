import { fireEvent, screen, waitFor } from "@testing-library/react"
import { useState } from "react"
import { afterEach, describe, expect, it, vi } from "vitest"
import { sessionBootstrapFixture } from "../../fixtures/sessionBootstrap"
import { bootstrapWith, installMockServer, renderAuthoringRoutes } from "../../test/authoringHarness"
import type { RefetchOutcome } from "../../hooks/useAuthoringResource"
import type { CampaignSessionDetail } from "../../types/campaignSession"
import { ParticipantForm } from "./ParticipantForm"

afterEach(() => {
    vi.unstubAllGlobals()
})

const SESSION = {
    session_id: "s1",
    session_number: 1,
    title: "T",
    status_code: "active",
    play_status: "scheduled",
    row_version: 3,
    participants: [],
    participant_role_options: { player_character: ["player_character", "guest"], npc: ["npc", "guest"] },
    events: [],
} as unknown as CampaignSessionDetail

const ADD = "/campaigns/c1/sessions/s1/participants"

// Holds the session the page would hold: its version only moves when a read lands (the button).
function Harness({ refetch }: { refetch: () => Promise<RefetchOutcome> }) {
    const [version, setVersion] = useState(3)
    return (
        <>
            <ParticipantForm
                campaignId="c1"
                session={{ ...SESSION, row_version: version }}
                presentCharacterIds={new Set()}
                refetch={refetch}
                refreshFailed={false}
            />
            <button type="button" onClick={() => setVersion(4)}>
                A newer read landed
            </button>
        </>
    )
}

function setup(refetch: () => Promise<RefetchOutcome>) {
    const server = installMockServer()
    server.on("GET", /\/campaigns\/c1\/world\/search/, {
        body: {
            items: [{ entity_id: "c9", category: "character", entity_type_code: "npc", name: "Doran", summary: null }],
            next_cursor: null,
        },
    })
    server.on("POST", ADD, {
        status: 201,
        body: { session_id: "s1", row_version: 4, changed: true, session_participant_id: "p1" },
    })
    renderAuthoringRoutes({
        initialEntry: "/x",
        bootstrap: bootstrapWith({
            campaigns: [{ ...sessionBootstrapFixture.campaigns[0]!, campaign_id: "c1" }],
        }),
        routes: [{ path: "/x", element: <Harness refetch={refetch} /> }],
    })
    return server
}

async function add() {
    fireEvent.focus(await screen.findByRole("combobox", { name: "Character" }))
    fireEvent.click(await screen.findByRole("option", { name: /Doran/ }))
    fireEvent.click(screen.getByRole("button", { name: "Add participant" }))
}

describe("ParticipantForm: a confirmed add whose refresh did not complete", () => {
    it("holds another add while the read is only superseded, until a version the server returned arrives", async () => {
        const refetch = vi.fn(async (): Promise<RefetchOutcome> => "superseded")
        const server = setup(refetch)
        await add()
        await waitFor(() => expect(refetch).toHaveBeenCalledTimes(1))
        // Version 4 was confirmed, but this form still holds version 3: a second add would send 3.
        await waitFor(() => expect(screen.getByRole("button", { name: "Add participant" })).toBeDisabled())
        expect(screen.getByText(/Saved\. The latest participant list could not be loaded/)).toBeInTheDocument()
        fireEvent.submit(screen.getByRole("form", { name: "Add a participant" }))
        expect(server.callsTo("POST", ADD)).toHaveLength(1)

        fireEvent.click(screen.getByRole("button", { name: "A newer read landed" }))
        await waitFor(() => expect(screen.getByRole("button", { name: "Add participant" })).toBeEnabled())
        expect(screen.queryByText(/Saved\. The latest participant list/)).toBeNull()
    })

    it("treats a completed read as resolved", async () => {
        const refetch = vi.fn(async (): Promise<RefetchOutcome> => "ok")
        setup(refetch)
        await add()
        await waitFor(() => expect(screen.queryByText(/Saved\. The latest participant list/)).toBeNull())
        expect(screen.getByRole("button", { name: "Add participant" })).toBeEnabled()
    })
})

// P15-C14-S03-T02 (plan §6.6; OD-C14-2): the GM picks any role the server's catalog offers for the
// chosen character, whatever its kind, and exactly that role is submitted.
describe("ParticipantForm: the GM-chosen role (OD-C14-2)", () => {
    const CATALOG = {
        player_character: ["player_character", "npc", "guest"],
        npc: ["npc", "player_character", "guest"],
        character: ["npc", "player_character", "guest"],
    }
    const PEOPLE = [
        { entity_id: "c1", category: "character", entity_type_code: "player_character", name: "Cael", summary: null },
        { entity_id: "c2", category: "character", entity_type_code: "npc", name: "Doran", summary: null },
        { entity_id: "c3", category: "character", entity_type_code: "character", name: "Bare", summary: null },
    ]

    function render(catalog: Record<string, string[]> | null = CATALOG) {
        const server = installMockServer()
        server.on("GET", /\/campaigns\/c1\/world\/search/, { body: { items: PEOPLE, next_cursor: null } })
        server.on("POST", ADD, {
            status: 201,
            body: { session_id: "s1", row_version: 4, changed: true, session_participant_id: "p1" },
        })
        renderAuthoringRoutes({
            initialEntry: "/x",
            bootstrap: bootstrapWith({
                campaigns: [{ ...sessionBootstrapFixture.campaigns[0]!, campaign_id: "c1" }],
            }),
            routes: [
                {
                    path: "/x",
                    element: (
                        <ParticipantForm
                            campaignId="c1"
                            session={{ ...SESSION, participant_role_options: catalog }}
                            presentCharacterIds={new Set()}
                            refetch={async () => "ok"}
                            refreshFailed={false}
                        />
                    ),
                },
            ],
        })
        return server
    }

    async function pick(name: RegExp) {
        fireEvent.focus(await screen.findByRole("combobox", { name: "Character" }))
        fireEvent.click(await screen.findByRole("option", { name }))
    }
    const roleBox = () => screen.getByRole("combobox", { name: "Role" })
    const choose = (role: string) => fireEvent.change(roleBox(), { target: { value: role } })
    const roleOptions = () =>
        Array.from(roleBox().querySelectorAll("option")).map((o) => o.textContent)

    it("lists every role the catalog offers for each kind, the kind's own role first by default", async () => {
        render()
        await pick(/Cael/)
        expect(roleOptions()).toEqual(["Player character", "NPC", "Guest"])
        expect(roleBox()).toHaveValue("player_character")
        await pick(/Bare/)
        expect(roleOptions()).toEqual(["NPC", "Player character", "Guest"])
        expect(roleBox()).toHaveValue("npc")
    })

    it.each([
        ["a player character as an NPC", /Cael/, "c1", "npc"],
        ["an NPC as a player character", /Doran/, "c2", "player_character"],
        ["a plain character as a player character", /Bare/, "c3", "player_character"],
        ["a plain character as a guest", /Bare/, "c3", "guest"],
        ["an NPC as a guest", /Doran/, "c2", "guest"],
    ])("keeps and submits exactly the chosen role: %s", async (_label, name, id, role) => {
        const server = render()
        await pick(name)
        choose(role)
        // The explicit choice is shown as chosen, never snapped back to the character's kind.
        expect(roleBox()).toHaveValue(role)
        fireEvent.click(screen.getByRole("button", { name: "Add participant" }))
        await waitFor(() => expect(server.callsTo("POST", ADD)).toHaveLength(1))
        expect(server.callsTo("POST", ADD)[0]!.body).toEqual({
            expected_row_version: 3,
            character_id: id,
            participation_role: role,
        })
    })

    it("keeps the choice when the next character is offered it, and resets to that character's first role when not", async () => {
        const server = render({ ...CATALOG, character: ["npc", "guest"] })
        await pick(/Cael/)
        choose("npc")
        await pick(/Doran/)
        expect(roleBox()).toHaveValue("npc")
        choose("player_character")
        await pick(/Bare/)
        expect(roleBox()).toHaveValue("npc")
        // The reset is a new choice: going back does not bring the earlier one back.
        await pick(/Doran/)
        expect(roleBox()).toHaveValue("npc")
        fireEvent.click(screen.getByRole("button", { name: "Add participant" }))
        await waitFor(() => expect(server.callsTo("POST", ADD)).toHaveLength(1))
        expect(server.callsTo("POST", ADD)[0]!.body).toMatchObject({ character_id: "c2", participation_role: "npc" })
    })

    it("clears the chosen role with Clear, so the next character starts from its own first role", async () => {
        const server = render()
        await pick(/Cael/)
        choose("guest")
        fireEvent.click(screen.getByRole("button", { name: "Clear" }))
        expect(screen.getByRole("combobox", { name: "Character" })).toHaveValue("")
        await pick(/Cael/)
        expect(roleBox()).toHaveValue("player_character")
        expect(server.callsTo("POST", ADD)).toHaveLength(0)
    })

    it("offers nothing and sends nothing without a catalog (a caller without canon.edit)", async () => {
        const server = render(null)
        await pick(/Cael/)
        expect(roleOptions()).toEqual([])
        expect(roleBox()).toBeDisabled()
        fireEvent.click(screen.getByRole("button", { name: "Add participant" }))
        expect((await screen.findAllByText("This character cannot take part in a session.")).length).toBeGreaterThan(0)
        expect(server.callsTo("POST", ADD)).toHaveLength(0)
    })
})
