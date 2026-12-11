import { act, fireEvent, screen, waitFor, within } from "@testing-library/react"
import { afterEach, describe, expect, it, vi } from "vitest"
import { controllerOperationsOf } from "../api/controllerHitPoints"
import type { ControllerOperation } from "../api/controllerHitPoints"
import { liveBody, publicBody } from "../fixtures/publicCharacter"
import { CharacterInventoryRoutePage } from "../pages/CharacterInventoryRoutePage"
import { CharacterSheetRoutePage } from "../pages/CharacterSheetRoutePage"
import { installMockServer, renderAuthoringRoutes } from "../test/authoringHarness"
import type { FetchCall, MockResponse } from "../test/authoringHarness"
import type { CharacterRead } from "../types/character"
import { CharacterInventoryPanel } from "./InventoryPanels"
import type { CharacterLive } from "./characters/ControllerHitPointsSection"

// P15-C20-S03-T03: the controller's equipment and attunement controls in the character inventory (PI1-PI7).

const INVENTORY = "/campaigns/c1/characters/pc-1/inventory"
const INTENT = (item: string, segment: string) => `/campaigns/c1/characters/pc-1/controller/items/${item}/${segment}`
const ITEMS = ["equip_item", "unequip_item", "attune_item", "end_item_attunement"]

interface Item {
    item_instance_id: string
    name: string
    display_name: string
    item_category_code: string
    rarity: string
    quantity: number
    condition_percentage: number | null
    is_equipped: boolean
    is_destroyed: boolean
    is_attuned: boolean
    last_event_id: string | null
    requires_attunement: boolean | null
}

function item(id: string, name: string, overrides: Partial<Item> = {}): Item {
    return {
        item_instance_id: id,
        name,
        display_name: name,
        item_category_code: "wondrous_item",
        rarity: "rare",
        quantity: 1,
        condition_percentage: null,
        is_equipped: false,
        is_destroyed: false,
        is_attuned: false,
        last_event_id: `${id}-e1`,
        requires_attunement: false,
        ...overrides,
    }
}

function fresh(): Item[] {
    return [
        item("sword", "Moonblade"),
        item("cloak", "Elven Cloak", { is_equipped: true }),
        item("ring", "Ring of Warmth", { requires_attunement: true }),
        item("amulet", "Amulet of Health", { requires_attunement: true, is_attuned: true }),
        item("veiled", "Veiled Ring", { requires_attunement: null }),
        item("shard", "Broken Wand", { is_destroyed: true, requires_attunement: true }),
    ]
}

const refusal = (status: number, code: string): MockResponse => ({
    status,
    body: { error: { code, message: "m", correlation_id: "x" } },
})

function setup({
    ops = ITEMS as ControllerOperation[],
    live,
    items = fresh(),
}: { ops?: ControllerOperation[] | null; live?: Partial<CharacterLive> | null; items?: Item[] } = {}) {
    const world = { items }
    const server = installMockServer()
    server.on("GET", INVENTORY, () => ({ body: world.items }))
    const characterRead = vi.fn(async () => "ok" as const)
    const characterLive: CharacterLive | undefined =
        live === null ? undefined : { campaignId: "c1", refetch: characterRead, stale: false, ...live }
    renderAuthoringRoutes({
        initialEntry: "/app/c1/characters/pc-1",
        routes: [
            {
                path: "/app/:campaignId/characters/:characterId",
                element: (
                    <CharacterInventoryPanel
                        embedded
                        campaignId="c1"
                        characterId="pc-1"
                        controllerOperations={ops === null ? undefined : new Set(ops)}
                        characterLive={characterLive}
                    />
                ),
            },
        ],
    })
    return { world, server, characterRead }
}

const loaded = () => screen.findByRole("link", { name: "Moonblade" })
const announcer = () => screen.getByTestId("authoring-announcer")
const writes = (calls: FetchCall[]) => calls.filter((call) => call.method !== "GET")
const reads = (calls: FetchCall[]) => calls.filter((call) => call.method === "GET" && call.path === INVENTORY)
const controls = () => screen.queryAllByRole("button", { name: /^(Equip|Unequip|Attune|End attunement) / })

afterEach(() => {
    vi.unstubAllGlobals()
})

describe("controller item controls: where they are offered (PI1)", () => {
    it.each([
        ["all four codes", ITEMS, true],
        ["only other controller codes", ["adjust_hit_points", "apply_character_condition"], false],
        ["an empty list", [], false],
        ["no operations passed", null, false],
    ])("offers controls only for %s", async (_label, ops, offered) => {
        const { server } = setup({ ops: ops as ControllerOperation[] | null })
        await loaded()
        expect(controls().length > 0).toBe(offered)
        expect(writes(server.calls)).toHaveLength(0)
    })

    it("offers nothing without the page's character read, even with the codes", async () => {
        setup({ live: null })
        await loaded()
        expect(controls()).toHaveLength(0)
    })

    it("offers only the listed codes", async () => {
        setup({ ops: ["unequip_item", "end_item_attunement"] })
        await loaded()
        expect(screen.getByRole("button", { name: "Unequip Elven Cloak" })).toBeInTheDocument()
        expect(screen.getByRole("button", { name: "End attunement Amulet of Health" })).toBeInTheDocument()
        expect(screen.queryByRole("button", { name: /^Equip / })).not.toBeInTheDocument()
        expect(screen.queryByRole("button", { name: /^Attune / })).not.toBeInTheDocument()
    })

    it("lists nothing for the public tier, even when the body names the codes", () => {
        const read = publicBody({ controller_operations: ITEMS }) as unknown as CharacterRead
        expect(controllerOperationsOf(read).size).toBe(0)
    })

    it("offers nothing on the inventory-only route, which never reads the character", async () => {
        const server = installMockServer()
        server.on("GET", INVENTORY, { body: fresh() })
        renderAuthoringRoutes({
            initialEntry: "/app/c1/characters/pc-1/inventory",
            routes: [{ path: "/app/:campaignId/characters/:characterId/inventory", element: <CharacterInventoryRoutePage /> }],
        })
        await loaded()
        expect(controls()).toHaveLength(0)
        expect(server.calls.map((call) => call.path)).toEqual([INVENTORY])
    })

    it("is offered in the record's inventory section from the character read's codes", async () => {
        const server = installMockServer()
        const sections = { details: true, sheet: false, relationships: false, inventory: true, parties: false, public_profile: true }
        // Later registrations win: anything else the page reads is simply refused.
        server.on("GET", /.*/, refusal(404, "not_found"))
        server.on("GET", "/campaigns/c1/characters/pc-1", {
            body: liveBody("full", { sections, controller_operations: ["equip_item"] }),
        })
        server.on("GET", INVENTORY, { body: fresh() })
        renderAuthoringRoutes({
            initialEntry: "/app/c1/characters/pc-1?section=inventory",
            routes: [{ path: "/app/:campaignId/characters/:characterId", element: <CharacterSheetRoutePage /> }],
        })
        expect(await screen.findByRole("button", { name: "Equip Moonblade" })).toBeInTheDocument()
        expect(screen.queryByRole("button", { name: /^Unequip / })).not.toBeInTheDocument()
    })
})

describe("controller item controls: per row (PI2, PI7)", () => {
    it("offers Equip or Unequip by state, Attune only when required is true, End attunement when attuned", async () => {
        setup()
        await loaded()
        const names = controls().map((button) => button.getAttribute("aria-label"))
        expect(names).toEqual([
            "Equip Moonblade",
            "Unequip Elven Cloak",
            "Equip Ring of Warmth",
            "Attune Ring of Warmth",
            "Equip Amulet of Health",
            "End attunement Amulet of Health",
            "Equip Veiled Ring",
        ])
    })

    it("offers nothing for a destroyed row and no Attune when requirement is unrevealed (null)", async () => {
        setup()
        await loaded()
        const shard = screen.getByRole("link", { name: "Broken Wand" }).closest("li")!
        expect(within(shard).queryAllByRole("button")).toHaveLength(0)
        const veiled = screen.getByRole("link", { name: "Veiled Ring" }).closest("li")!
        expect(within(veiled).queryByRole("button", { name: /Attune/ })).not.toBeInTheDocument()
    })

    it("names each control with its item and works from the keyboard", async () => {
        const { server } = setup()
        server.on("POST", INTENT("sword", "equip"), {
            body: { event_id: "e", item_instance_id: "sword", last_event_id: "e", is_equipped: true, is_attuned: false },
        })
        await loaded()
        const button = screen.getByRole("button", { name: "Equip Moonblade" })
        expect(button.tagName).toBe("BUTTON")
        expect(button).toHaveAttribute("type", "button")
        button.focus()
        expect(button).toHaveFocus()
        // A native button activates on Enter and Space; jsdom models that as a click.
        fireEvent.click(button)
        await waitFor(() => expect(writes(server.calls)).toHaveLength(1))
    })
})

describe("controller item controls: requests (PI3)", () => {
    it.each([
        ["Equip Moonblade", "sword", "equip", "sword-e1"],
        ["Unequip Elven Cloak", "cloak", "unequip", "cloak-e1"],
        ["Attune Ring of Warmth", "ring", "attune", "ring-e1"],
        ["End attunement Amulet of Health", "amulet", "end-attunement", "amulet-e1"],
    ])("%s sends only the row's token", async (name, id, segment, token) => {
        const { server } = setup()
        server.on("POST", INTENT(id, segment), {
            body: { event_id: "e", item_instance_id: id, last_event_id: "e", is_equipped: true, is_attuned: false },
        })
        await loaded()
        fireEvent.click(screen.getByRole("button", { name }))
        await waitFor(() => expect(writes(server.calls)).toHaveLength(1))
        const [call] = writes(server.calls)
        expect(call!.path).toBe(INTENT(id, segment))
        expect(call!.body).toEqual({ expected_last_event_id: token })
    })

    it("sends the token of the latest read, not an earlier one", async () => {
        const { server, world } = setup()
        server.on("POST", INTENT("sword", "equip"), () => {
            world.items = world.items.map((row) =>
                row.item_instance_id === "sword" ? { ...row, is_equipped: true, last_event_id: "sword-e2" } : row,
            )
            return { body: { event_id: "e2", item_instance_id: "sword", last_event_id: "sword-e2", is_equipped: true, is_attuned: false } }
        })
        server.on("POST", INTENT("sword", "unequip"), {
            body: { event_id: "e3", item_instance_id: "sword", last_event_id: "sword-e3", is_equipped: false, is_attuned: false },
        })
        await loaded()
        fireEvent.click(screen.getByRole("button", { name: "Equip Moonblade" }))
        fireEvent.click(await screen.findByRole("button", { name: "Unequip Moonblade" }))
        await waitFor(() => expect(writes(server.calls)).toHaveLength(2))
        expect(writes(server.calls)[1]!.body).toEqual({ expected_last_event_id: "sword-e2" })
    })

    it("sends null for an item with no state yet", async () => {
        const { server } = setup({ items: [item("sword", "Moonblade", { last_event_id: null })] })
        server.on("POST", INTENT("sword", "equip"), {
            body: { event_id: "e", item_instance_id: "sword", last_event_id: "e", is_equipped: true, is_attuned: false },
        })
        await loaded()
        fireEvent.click(screen.getByRole("button", { name: "Equip Moonblade" }))
        await waitFor(() => expect(writes(server.calls)).toHaveLength(1))
        expect(writes(server.calls)[0]!.body).toEqual({ expected_last_event_id: null })
    })
})

describe("controller item controls: outcomes (PI4, PI5)", () => {
    it("re-reads the inventory after a success and then announces it", async () => {
        const { server, world } = setup()
        server.on("POST", INTENT("ring", "attune"), () => {
            world.items = world.items.map((row) => (row.item_instance_id === "ring" ? { ...row, is_attuned: true } : row))
            return { body: { event_id: "e", item_instance_id: "ring", last_event_id: "e", is_equipped: false, is_attuned: true } }
        })
        await loaded()
        expect(reads(server.calls)).toHaveLength(1)
        fireEvent.click(screen.getByRole("button", { name: "Attune Ring of Warmth" }))
        await waitFor(() => expect(announcer()).toHaveTextContent("Attuned to Ring of Warmth."))
        expect(reads(server.calls)).toHaveLength(2)
        expect(screen.getByRole("button", { name: "End attunement Ring of Warmth" })).toBeInTheDocument()
    })

    it.each([
        ["stale_write", 409, "stale_write", "Equip Moonblade", "sword", "equip", "This item changed since you last looked.", false],
        ["404", 404, "not_found", "Equip Moonblade", "sword", "equip", "Your character no longer carries this item.", true],
        ["403", 403, "forbidden", "Equip Moonblade", "sword", "equip", "You no longer control this character here.", true],
    ])("%s says so and reads again", async (_label, status, code, name, id, segment, text, character) => {
        const { server, characterRead } = setup()
        server.on("POST", INTENT(id, segment), refusal(status, code))
        await loaded()
        fireEvent.click(screen.getByRole("button", { name }))
        expect(await screen.findByRole("alert")).toHaveTextContent(text)
        expect(reads(server.calls)).toHaveLength(2)
        expect(characterRead).toHaveBeenCalledTimes(character ? 1 : 0)
        expect(screen.queryByRole("button", { name: /Retry|Try again/ })).not.toBeInTheDocument()
    })

    it.each([
        ["attunement_not_allowed on attune", "Attune Ring of Warmth", "ring", "attune", "attunement_not_allowed", "Can't attune: at the limit or not attunable."],
        ["attunement_not_allowed on end", "End attunement Amulet of Health", "amulet", "end-attunement", "attunement_not_allowed", "Your character is not attuned to this item."],
        ["item_definition_version_mismatch", "Attune Ring of Warmth", "ring", "attune", "item_definition_version_mismatch", "different rules version"],
        ["item_destroyed", "Equip Moonblade", "sword", "equip", "item_destroyed", "This item is destroyed."],
        ["clock_required", "Equip Moonblade", "sword", "equip", "clock_required", "no current time yet"],
    ])("%s has its own message and no extra read", async (_label, name, id, segment, code, text) => {
        const { server, characterRead } = setup()
        server.on("POST", INTENT(id, segment), refusal(409, code))
        await loaded()
        fireEvent.click(screen.getByRole("button", { name }))
        expect(await screen.findByRole("alert")).toHaveTextContent(text)
        expect(reads(server.calls)).toHaveLength(1)
        expect(characterRead).not.toHaveBeenCalled()
    })
})

describe("controller item controls: busy, hold and retry (PI6)", () => {
    it("is busy until the re-read answers", async () => {
        const { server } = setup()
        let release: () => void = () => {}
        const gate = new Promise<void>((resolve) => {
            release = resolve
        })
        server.on("POST", INTENT("sword", "equip"), {
            body: { event_id: "e", item_instance_id: "sword", last_event_id: "e", is_equipped: true, is_attuned: false },
        })
        await loaded()
        server.on("GET", INVENTORY, async () => {
            await gate
            return { body: fresh() }
        })
        fireEvent.click(screen.getByRole("button", { name: "Equip Moonblade" }))
        await waitFor(() => expect(reads(server.calls)).toHaveLength(2))
        for (const button of controls()) expect(button).toBeDisabled()
        fireEvent.click(screen.getByRole("button", { name: "Unequip Elven Cloak" }))
        expect(writes(server.calls)).toHaveLength(1)
        await act(async () => release())
        await waitFor(() => expect(screen.getByRole("button", { name: "Unequip Elven Cloak" })).toBeEnabled())
    })

    it("holds changes when the re-read fails, keeps the last list and reads only on request", async () => {
        const { server } = setup()
        server.on("POST", INTENT("sword", "equip"), {
            body: { event_id: "e", item_instance_id: "sword", last_event_id: "e", is_equipped: true, is_attuned: false },
        })
        await loaded()
        server.on("GET", INVENTORY, { networkError: true })
        fireEvent.click(screen.getByRole("button", { name: "Equip Moonblade" }))
        await screen.findByRole("button", { name: "Read the inventory again" })
        expect(screen.getByRole("link", { name: "Moonblade" })).toBeInTheDocument()
        for (const button of controls()) expect(button).toBeDisabled()
        server.on("GET", INVENTORY, { body: fresh() })
        fireEvent.click(screen.getByRole("button", { name: "Read the inventory again" }))
        await waitFor(() => expect(screen.getByRole("button", { name: "Equip Moonblade" })).toBeEnabled())
        expect(writes(server.calls)).toHaveLength(1)
    })

    it("retries a lost answer with the same key and body", async () => {
        const { server } = setup()
        let attempts = 0
        server.on("POST", INTENT("sword", "equip"), () => {
            attempts += 1
            return attempts === 1
                ? { networkError: true }
                : { body: { event_id: "e", item_instance_id: "sword", last_event_id: "e", is_equipped: true, is_attuned: false } }
        })
        await loaded()
        fireEvent.click(screen.getByRole("button", { name: "Equip Moonblade" }))
        fireEvent.click(await screen.findByRole("button", { name: /Try again|Retry/ }))
        await waitFor(() => expect(writes(server.calls)).toHaveLength(2))
        const [first, second] = writes(server.calls)
        expect(second!.body).toEqual(first!.body)
        expect(second!.headers["Idempotency-Key"]).toBe(first!.headers["Idempotency-Key"])
        expect(first!.headers["Idempotency-Key"]).toBeTruthy()
    })

    it("does not retry a confirmed refusal", async () => {
        const { server } = setup()
        server.on("POST", INTENT("ring", "attune"), refusal(409, "attunement_not_allowed"))
        await loaded()
        fireEvent.click(screen.getByRole("button", { name: "Attune Ring of Warmth" }))
        await screen.findByRole("alert")
        expect(screen.queryByRole("button", { name: /Try again|Retry/ })).not.toBeInTheDocument()
        expect(writes(server.calls)).toHaveLength(1)
    })

    it("holds changes while the page's character read is stale", async () => {
        setup({ live: { stale: true } })
        await loaded()
        for (const button of controls()) expect(button).toBeDisabled()
    })
})
