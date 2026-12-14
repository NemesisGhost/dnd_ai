import { act, fireEvent, screen, waitFor, within } from "@testing-library/react"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"
import { installCampaignShellMocks, openApp } from "./test/campaignRoutes"
import type { MockServer } from "./test/authoringHarness"

vi.mock("./hooks/useSessionBootstrap", () => ({ useSessionBootstrap: vi.fn() }))
vi.mock("./api/userPreferences", () => ({
  recordLastVisitedCampaign: vi.fn(() => Promise.resolve()),
}))

const S = "/campaigns/mundivita/sessions/s1"
const RUN = "/app/mundivita/sessions/s1/run"

const TIME = (id: string, display: string) => ({
  world_time_id: id,
  calendar_id: null,
  year: null,
  month_number: null,
  day: null,
  hour: null,
  minute: null,
  label: display,
  precision: "narrative",
  sort_key: 1,
  display,
})

function session(extra: Record<string, unknown> = {}) {
  return {
    session_id: "s1",
    session_number: 1,
    title: "The Hollow Road",
    status_code: "active",
    started_at: null,
    ended_at: null,
    summary: null,
    start_world_time_id: null,
    end_world_time_id: null,
    scheduled_for: null,
    play_status: "scheduled",
    row_version: 3,
    available_actions: ["update", "start", "manage_participants", "archive"],
    participants: [],
    participant_role_options: {
      player_character: ["player_character", "guest"],
      npc: ["npc", "guest"],
    },
    events: [],
    ...extra,
  }
}

const playing = (extra: Record<string, unknown> = {}) =>
  session({
    started_at: "2026-10-12T19:30:00Z",
    play_status: "in_progress",
    available_actions: ["update", "manage_participants", "log", "end"],
    ...extra,
  })

let server: MockServer

beforeEach(() => {
  server = installCampaignShellMocks()
  server.on("GET", "/campaigns/mundivita/clock", {
    body: { current: { world_time_id: "t1", display: "Year 1" }, row_version: 1, inherited: false, last_event_id: "e1" },
  })
  server.on("GET", /\/campaigns\/mundivita\/world-times/, {
    body: { items: [TIME("t2", "Year 2"), TIME("t1", "Year 1")], next_cursor: null },
  })
  server.on("GET", "/campaigns/mundivita/authoring/encounters?session_id=s1", { body: { items: [] } })
  server.on("GET", "/campaigns/mundivita/calendars", { body: { calendars: [] } })
  server.on("GET", /\/campaigns\/mundivita\/world\/search/, {
    body: {
      items: [
        { entity_id: "c1", category: "character", entity_type_code: "player_character", name: "Cael", summary: null },
        { entity_id: "c2", category: "character", entity_type_code: "npc", name: "Doran", summary: null },
        { entity_id: "c3", category: "character", entity_type_code: "character", name: "Bare", summary: null },
      ],
      next_cursor: null,
    },
  })
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe("session run page", () => {
  it("loads with one main and one h1 and shows the status and the clock", async () => {
    server.on("GET", S, { body: session() })
    openApp("/app/mundivita/sessions/s1/run")
    expect(
      await screen.findByRole("heading", { level: 1, name: "Run: The Hollow Road" }),
    ).toBeInTheDocument()
    expect(screen.getAllByRole("main")).toHaveLength(1)
    expect(screen.getByText("Scheduled")).toBeInTheDocument()
    expect(await screen.findByText("Now: Year 1")).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "End session" })).toBeNull()
  })

  it("starts with the version it saw, defaulting to the campaign time", async () => {
    let state = session()
    server.on("GET", S, () => ({ body: state }))
    server.on("POST", `${S}/start`, () => {
      state = playing({ row_version: 4 })
      return { body: { session_id: "s1", row_version: 4, changed: true } }
    })
    openApp(`${RUN}?section=log`)
    fireEvent.click(await screen.findByRole("button", { name: "Start session" }))
    await waitFor(() => expect(server.callsTo("POST", `${S}/start`)).toHaveLength(1))
    const [call] = server.callsTo("POST", `${S}/start`)
    expect(call!.body).toEqual({ expected_row_version: 3, start_world_time_id: null })
    expect(call!.headers["Idempotency-Key"]).toBeTruthy()
    expect(await screen.findByText("In progress")).toBeInTheDocument()
    await waitFor(() =>
      expect(screen.getByTestId("authoring-announcer")).toHaveTextContent("Session started"),
    )
  })

  it("explains why a start was refused", async () => {
    server.on("GET", S, { body: session() })
    server.on("POST", `${S}/start`, {
      status: 409,
      body: { error: { code: "another_session_in_progress", message: "m", correlation_id: "c" } },
    })
    openApp(`${RUN}?section=log`)
    fireEvent.click(await screen.findByRole("button", { name: "Start session" }))
    expect(await screen.findByRole("alert")).toHaveTextContent("Another session of this campaign")
  })

  it("adds a participant, validating the choice first, and removes one", async () => {
    server.on("GET", S, {
      body: session({
        participants: [
          { session_participant_id: "p1", character_id: "c9", character_name: "Mira", character_kind: "npc", participation_role: "npc", added_at: "2026-10-12T19:00:00Z", removed_at: null },
        ],
      }),
    })
    server.on("POST", `${S}/participants`, {
      status: 201,
      body: { session_id: "s1", row_version: 4, changed: true, session_participant_id: "p2" },
    })
    server.on("POST", `${S}/participants/p1/remove`, {
      body: { session_id: "s1", row_version: 4, changed: true, session_participant_id: "p1" },
    })
    openApp("/app/mundivita/sessions/s1/run")
    expect(await rosterRow("Mira")).toHaveTextContent("Mira (NPC; role: NPC). Present.")
    fireEvent.click(screen.getByRole("button", { name: "Add participant" }))
    expect((await screen.findAllByText("Choose a character.")).length).toBeGreaterThan(0)
    expect(server.callsTo("POST", /./)).toHaveLength(0)

    fireEvent.focus(screen.getByRole("combobox", { name: "Character" }))
    fireEvent.click(await screen.findByRole("option", { name: /Cael/ }))
    fireEvent.change(screen.getByRole("combobox", { name: "Role" }), { target: { value: "player_character" } })
    fireEvent.click(screen.getByRole("button", { name: "Add participant" }))
    await waitFor(() => expect(server.callsTo("POST", `${S}/participants`)).toHaveLength(1))
    expect(server.callsTo("POST", `${S}/participants`)[0]!.body).toEqual({
      expected_row_version: 3,
      character_id: "c1",
      participation_role: "player_character",
    })

    fireEvent.click(screen.getByRole("button", { name: "Remove Mira" }))
    await waitFor(() => expect(server.callsTo("POST", `${S}/participants/p1/remove`)).toHaveLength(1))
  })

  it("records a log entry with GM notes and lists the entries", async () => {
    let state = playing()
    server.on("GET", S, () => ({ body: state }))
    server.on("POST", `${S}/log`, () => {
      state = playing({
        events: [
          { event_id: "ev1", name: "The party enters the crypt.", summary: null, event_type_code: "session_narrative", event_status_code: "recorded", world_time_id: "t1", details: "The door is trapped" },
        ],
      })
      return { status: 201, body: { session_id: "s1", row_version: 3, changed: true, event_id: "ev1" } }
    })
    openApp("/app/mundivita/sessions/s1/run")
    fireEvent.click(await screen.findByRole("button", { name: "Record entry" }))
    expect((await screen.findAllByText("Enter what happened.")).length).toBeGreaterThan(0)
    expect(server.callsTo("POST", /./)).toHaveLength(0)
    fireEvent.change(screen.getByLabelText(/What happened/), { target: { value: "The party enters the crypt." } })
    fireEvent.change(screen.getByLabelText("GM notes"), { target: { value: "The door is trapped" } })
    fireEvent.click(screen.getByRole("button", { name: "Record entry" }))
    await waitFor(() => expect(server.callsTo("POST", `${S}/log`)).toHaveLength(1))
    expect(server.callsTo("POST", `${S}/log`)[0]!.body).toEqual({
      entry: "The party enters the crypt.",
      details: "The door is trapped",
      world_time_id: null,
    })
    const log = await screen.findByRole("list", { name: "Session log" })
    expect(within(log).getByText("The party enters the crypt.")).toBeInTheDocument()
    expect(within(log).getByText(/GM notes: The door is trapped/)).toBeInTheDocument()
  })

  it("ends after a confirmation with the recap", async () => {
    server.on("GET", S, { body: playing() })
    server.on("POST", `${S}/end`, {
      body: { session_id: "s1", row_version: 4, changed: true },
    })
    openApp(`${RUN}?section=end`)
    fireEvent.click(await screen.findByRole("button", { name: "End session" }))
    expect(server.callsTo("POST", /./)).toHaveLength(0)
    const dialog = await screen.findByRole("dialog", { name: "End this session?" })
    fireEvent.change(within(dialog).getByLabelText(/Recap/), { target: { value: "They survived." } })
    fireEvent.click(within(dialog).getByRole("button", { name: "End session" }))
    await waitFor(() => expect(server.callsTo("POST", `${S}/end`)).toHaveLength(1))
    expect(server.callsTo("POST", `${S}/end`)[0]!.body).toEqual({
      expected_row_version: 3,
      end_world_time_id: null,
      summary: "They survived.",
    })
  })

  it("shows a finished session as completed with no controls", async () => {
    server.on("GET", S, {
      body: session({ play_status: "completed", ended_at: "2026-10-12T22:00:00Z", available_actions: ["update", "archive"] }),
    })
    openApp("/app/mundivita/sessions/s1/run")
    expect(await screen.findByText("Completed")).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "Start session" })).toBeNull()
    expect(screen.queryByRole("button", { name: "End session" })).toBeNull()
    expect(screen.queryByRole("button", { name: "Record entry" })).toBeNull()
  })

  describe("participants", () => {
    const person = (
      id: string,
      characterId: string,
      name: string,
      role: string,
      removedAt: string | null = null,
      kind: string = role === "guest" ? "npc" : role,
    ) => ({
      session_participant_id: id,
      character_id: characterId,
      character_name: name,
      character_kind: kind,
      participation_role: role,
      added_at: "2026-10-12T19:00:00Z",
      removed_at: removedAt,
    })
    const CAEL = person("p2", "c1", "Cael", "player_character")
    const DUPLICATE = {
      status: 409,
      body: { error: { code: "session_participant_exists", message: "m", correlation_id: "c" } },
    }

    async function pickCael() {
      fireEvent.focus(await screen.findByRole("combobox", { name: "Character" }))
      fireEvent.click(await screen.findByRole("option", { name: /Cael/ }))
    }

    async function pick(name: RegExp) {
      fireEvent.focus(await screen.findByRole("combobox", { name: "Character" }))
      fireEvent.click(await screen.findByRole("option", { name }))
    }
    const roleOptions = () =>
      within(screen.getByRole("combobox", { name: "Role" }))
        .queryAllByRole("option")
        .map((o) => o.textContent)

    it("offers only the roles that fit the chosen character and repairs the choice when it changes", async () => {
      server.on("GET", S, { body: session() })
      openApp("/app/mundivita/sessions/s1/run?section=participants")
      await pick(/Cael/)
      expect(roleOptions()).toEqual(["Player character", "Guest"])
      expect(screen.getByRole("combobox", { name: "Role" })).toHaveValue("player_character")
      // Choosing the other kind swaps the options and the default.
      await pick(/Doran/)
      expect(roleOptions()).toEqual(["NPC", "Guest"])
      expect(screen.getByRole("combobox", { name: "Role" })).toHaveValue("npc")
    })

    it("keeps an explicitly chosen Guest across characters and submits it", async () => {
      server.on("GET", S, { body: session() })
      server.on("POST", `${S}/participants`, {
        status: 201,
        body: { session_id: "s1", row_version: 4, changed: true, session_participant_id: "p9" },
      })
      openApp("/app/mundivita/sessions/s1/run?section=participants")
      await pick(/Cael/)
      fireEvent.change(screen.getByRole("combobox", { name: "Role" }), { target: { value: "guest" } })
      await pick(/Doran/)
      expect(screen.getByRole("combobox", { name: "Role" })).toHaveValue("guest")
      fireEvent.click(screen.getByRole("button", { name: "Add participant" }))
      await waitFor(() => expect(server.callsTo("POST", `${S}/participants`)).toHaveLength(1))
      expect(server.callsTo("POST", `${S}/participants`)[0]!.body).toEqual({
        expected_row_version: 3,
        character_id: "c2",
        participation_role: "guest",
      })
    })

    it("offers no role for a character that cannot take part, and sends nothing", async () => {
      server.on("GET", S, { body: session() })
      openApp("/app/mundivita/sessions/s1/run?section=participants")
      await pick(/Bare/)
      expect(roleOptions()).toEqual([])
      expect(screen.getByRole("combobox", { name: "Role" })).toBeDisabled()
      fireEvent.click(screen.getByRole("button", { name: "Add participant" }))
      expect((await screen.findAllByText("This character cannot take part in a session.")).length).toBeGreaterThan(0)
      expect(server.callsTo("POST", /./)).toHaveLength(0)
    })

    it("explains a role mismatch and an unusable character differently, keeping the choice", async () => {
      server.on("GET", S, { body: session() })
      let code = "session_participant_role_mismatch"
      server.on("POST", `${S}/participants`, () => ({
        status: 400,
        body: { error: { code, message: "m", correlation_id: "c" } },
      }))
      openApp("/app/mundivita/sessions/s1/run?section=participants")
      await pickCael()
      fireEvent.click(screen.getByRole("button", { name: "Add participant" }))
      expect(await screen.findByRole("alert")).toHaveTextContent("That role does not fit this character")
      expect(screen.getByRole("combobox", { name: "Character" })).toHaveValue("Cael")
      code = "session_participant_invalid"
      fireEvent.click(screen.getByRole("button", { name: "Add participant" }))
      expect(await screen.findByText(/only published, active characters of this world can/)).toBeInTheDocument()
      expect(screen.queryByText(/does not fit this character/)).toBeNull()
      expect(screen.getByRole("combobox", { name: "Character" })).toHaveValue("Cael")
    })

    it("does not send a second add while the first is pending", async () => {
      server.on("GET", S, { body: session() })
      let release: () => void = () => undefined
      server.on(
        "POST",
        `${S}/participants`,
        () =>
          new Promise((resolve) => {
            release = () =>
              resolve({ status: 201, body: { session_id: "s1", row_version: 4, changed: true, session_participant_id: "p9" } })
          }),
      )
      openApp("/app/mundivita/sessions/s1/run?section=participants")
      await pickCael()
      fireEvent.click(screen.getByRole("button", { name: "Add participant" }))
      await waitFor(() => expect(server.callsTo("POST", `${S}/participants`)).toHaveLength(1))
      const saving = screen.getByRole("button", { name: "Saving…" })
      expect(saving).toBeDisabled()
      fireEvent.click(saving)
      expect(server.callsTo("POST", `${S}/participants`)).toHaveLength(1)
      release()
    })

    it("says an add was saved when the roster re-read failed, holds a second add, and retries with a read only", async () => {
      let state = session()
      let failRead = false
      server.on("GET", S, () => (failRead ? { status: 500, body: {} } : { body: state }))
      server.on("POST", `${S}/participants`, () => {
        state = session({ row_version: 4, participants: [CAEL] })
        failRead = true
        return { status: 201, body: { session_id: "s1", row_version: 4, changed: true, session_participant_id: "p2" } }
      })
      openApp(`${RUN}?section=participants`)
      await pickCael()
      fireEvent.click(screen.getByRole("button", { name: "Add participant" }))
      expect(await screen.findByText(/The latest session data could not be loaded/)).toBeInTheDocument()
      expect(screen.getByText(/Saved\. The latest participant list could not be loaded/)).toBeInTheDocument()
      // The page offers the one read retry; the add form is held and the add is not repeated.
      expect(screen.getByRole("button", { name: "Add participant" })).toBeDisabled()
      expect(screen.getAllByRole("button", { name: "Try again" })).toHaveLength(1)
      expect(server.callsTo("POST", `${S}/participants`)).toHaveLength(1)

      failRead = false
      fireEvent.click(screen.getByRole("button", { name: "Try again" }))
      expect(await rosterRow("Cael")).toHaveTextContent("Cael (Player character; role: Player character). Present.")
      expect(screen.queryByText(/Saved\. The latest participant list/)).toBeNull()
      expect(screen.getByRole("button", { name: "Add participant" })).toBeEnabled()
      expect(server.callsTo("POST", `${S}/participants`)).toHaveLength(1)
    })

    it("retries an add whose answer was lost with the same key and the version it first sent", async () => {
      let state = session()
      server.on("GET", S, () => ({ body: state }))
      let attempts = 0
      server.on("POST", `${S}/participants`, () => {
        attempts += 1
        if (attempts === 1) {
          // The server applied it, but the answer never arrived; the roster moved on meanwhile.
          state = session({ row_version: 4, participants: [CAEL] })
          return { networkError: true }
        }
        return { status: 201, body: { session_id: "s1", row_version: 4, changed: true, session_participant_id: "p2" } }
      })
      openApp(`${RUN}?section=participants`)
      await pickCael()
      fireEvent.click(screen.getByRole("button", { name: "Add participant" }))
      expect(await screen.findByRole("alert")).toHaveTextContent("cannot tell whether this was saved")
      fireEvent.click(screen.getByRole("button", { name: "Retry" }))
      await waitFor(() => expect(server.callsTo("POST", `${S}/participants`)).toHaveLength(2))
      const [first, second] = server.callsTo("POST", `${S}/participants`)
      expect(second!.body).toEqual(first!.body)
      expect(first!.body).toMatchObject({ expected_row_version: 3 })
      expect(second!.headers["Idempotency-Key"]).toBe(first!.headers["Idempotency-Key"])
    })

    it("lists active participants with roles on load and the removed ones separately", async () => {
      server.on("GET", S, {
        body: session({
          participants: [
            person("p1", "c9", "Mira", "npc"),
            person("p3", "c8", "Borin", "guest", "2026-10-12T20:00:00Z"),
          ],
        }),
      })
      openApp("/app/mundivita/sessions/s1/run")
      expect(await rosterRow("Mira")).toHaveTextContent("Mira (NPC; role: NPC). Present.")
      const borin = await rosterRow("Borin")
      expect(borin).toHaveTextContent("Borin (NPC; role: Guest). Left.")
      expect(borin).toHaveTextContent("Removed:")
      expect(screen.queryByRole("button", { name: "Remove Borin" })).toBeNull()
    })

    it("shows the roster, without management controls, when participants cannot be edited", async () => {
      server.on("GET", S, {
        body: session({
          play_status: "completed",
          ended_at: "2026-10-12T22:00:00Z",
          available_actions: ["update", "archive"],
          participants: [person("p1", "c9", "Mira", "npc")],
        }),
      })
      openApp("/app/mundivita/sessions/s1/run")
      expect(await rosterRow("Mira")).toHaveTextContent("Mira (NPC; role: NPC). Present.")
      expect(screen.queryByRole("button", { name: "Remove Mira" })).toBeNull()
      expect(screen.queryByRole("button", { name: "Add participant" })).toBeNull()
    })

    it("explains a refused add on a session that is not active", async () => {
      server.on("GET", S, { body: session({ status_code: "pending", available_actions: ["manage_participants"] }) })
      server.on("POST", `${S}/participants`, {
        status: 409,
        body: { error: { code: "session_not_active", message: "m", correlation_id: "c" } },
      })
      openApp(`${RUN}?section=participants`)
      await pickCael()
      fireEvent.click(screen.getByRole("button", { name: "Add participant" }))
      const panel = screen.getByRole("region", { name: "Participants" })
      expect(await within(panel).findByText(/This session is not active, so it cannot be changed/)).toBeInTheDocument()
    })

    it("shows a duplicate conflict, reloads the roster, and keeps the message after the version changes", async () => {
      let state = session()
      server.on("GET", S, () => ({ body: state }))
      server.on("POST", `${S}/participants`, () => {
        // Someone else added Cael first, which also moved the row version.
        state = session({ row_version: 4, participants: [CAEL] })
        return DUPLICATE
      })
      openApp("/app/mundivita/sessions/s1/run")
      await pickCael()
      fireEvent.click(screen.getByRole("button", { name: "Add participant" }))
      expect(await rosterRow("Cael")).toHaveTextContent("Cael (Player character; role: Player character). Present.")
      expect(server.callsTo("GET", S).length).toBeGreaterThanOrEqual(2)
      expect(screen.getByText("That character is already in this session.")).toBeInTheDocument()
    })

    it("stops a duplicate before it is sent and does not offer present characters", async () => {
      server.on("GET", S, { body: session({ participants: [CAEL] }) })
      openApp("/app/mundivita/sessions/s1/run")
      await rosterRow("Cael")
      fireEvent.focus(screen.getByRole("combobox", { name: "Character" }))
      await waitFor(() => expect(server.callsTo("GET", /world\/search/).length).toBeGreaterThan(0))
      expect(screen.queryByRole("option", { name: /Cael/ })).toBeNull()
    })

    it("recovers from a stale write: loads the latest version, keeps the choice, resubmits with it", async () => {
      let state = session()
      server.on("GET", S, () => ({ body: state }))
      let attempts = 0
      server.on("POST", `${S}/participants`, () => {
        attempts += 1
        if (attempts === 1) {
          state = session({ row_version: 4 })
          return { status: 409, body: { error: { code: "stale_write", message: "m", correlation_id: "c" } } }
        }
        state = session({ row_version: 5, participants: [CAEL] })
        return { status: 201, body: { session_id: "s1", row_version: 5, changed: true, session_participant_id: "p2" } }
      })
      openApp("/app/mundivita/sessions/s1/run")
      await pickCael()
      fireEvent.change(screen.getByRole("combobox", { name: "Role" }), { target: { value: "player_character" } })
      fireEvent.click(screen.getByRole("button", { name: "Add participant" }))
      fireEvent.click(await screen.findByRole("button", { name: "Load latest version" }))
      await waitFor(() => expect(screen.queryByRole("button", { name: "Load latest version" })).toBeNull())
      expect(screen.getByRole("combobox", { name: "Character" })).toHaveValue("Cael")
      fireEvent.click(screen.getByRole("button", { name: "Add participant" }))
      await waitFor(() => expect(server.callsTo("POST", `${S}/participants`)).toHaveLength(2))
      expect(server.callsTo("POST", `${S}/participants`)[0]!.body).toMatchObject({ expected_row_version: 3 })
      expect(server.callsTo("POST", `${S}/participants`)[1]!.body).toMatchObject({
        expected_row_version: 4,
        character_id: "c1",
        participation_role: "player_character",
      })
      expect(await rosterRow("Cael")).toHaveTextContent("Cael (Player character; role: Player character). Present.")
    })

    it("falls back to a visible message for an unrecognised or non-JSON conflict", async () => {
      server.on("GET", S, { body: session({ participants: [person("p1", "c9", "Mira", "npc")] }) })
      server.on("POST", `${S}/participants`, { status: 409 })
      server.on("POST", `${S}/participants/p1/remove`, { status: 409 })
      openApp("/app/mundivita/sessions/s1/run")
      await pickCael()
      fireEvent.click(screen.getByRole("button", { name: "Add participant" }))
      expect(await screen.findByRole("alert")).toHaveTextContent("conflicts with the record's current state")
      fireEvent.click(screen.getByRole("button", { name: "Remove Mira" }))
      await waitFor(() => expect(server.callsTo("POST", `${S}/participants/p1/remove`)).toHaveLength(1))
      await waitFor(() => expect(screen.getAllByRole("alert")).toHaveLength(2))
    })

    it("updates the roster after a successful add and remove, and lets a removed character be added again", async () => {
      let state = session({ participants: [CAEL] })
      server.on("GET", S, () => ({ body: state }))
      server.on("POST", `${S}/participants/p2/remove`, () => {
        state = session({ row_version: 4, participants: [{ ...CAEL, removed_at: "2026-10-12T20:00:00Z" }] })
        return { body: { session_id: "s1", row_version: 4, changed: true, session_participant_id: "p2" } }
      })
      server.on("POST", `${S}/participants`, () => {
        state = session({
          row_version: 5,
          participants: [{ ...CAEL, removed_at: "2026-10-12T20:00:00Z" }, person("p4", "c1", "Cael", "guest")],
        })
        return { status: 201, body: { session_id: "s1", row_version: 5, changed: true, session_participant_id: "p4" } }
      })
      openApp("/app/mundivita/sessions/s1/run")
      fireEvent.click(await screen.findByRole("button", { name: "Remove Cael" }))
      await waitFor(() => expect(screen.queryByRole("button", { name: "Remove Cael" })).toBeNull())
      expect(await rosterRow("Cael")).toHaveTextContent("Cael (Player character; role: Player character). Left.")

      await pickCael() // the removed character is offered again
      fireEvent.click(screen.getByRole("button", { name: "Add participant" }))
      // Two stints of the same character are two rows: the earlier one has left, the new one is present.
      await waitFor(async () => expect(await screen.findAllByRole("link", { name: "Cael" })).toHaveLength(2))
      const stints = (await screen.findAllByRole("link", { name: "Cael" })).map((l) => l.closest("li")!.textContent)
      expect(stints[0]).toContain("role: Guest). Present.")
      expect(stints[1]).toContain("role: Player character). Left.")
      expect(server.callsTo("POST", `${S}/participants`)[0]!.body).toMatchObject({ expected_row_version: 4 })
    })
  })

  it("denies the page to a member who cannot edit canon", async () => {
    openApp("/app/mundivita/sessions/s1/run", ["campaign.view"])
    expect(await screen.findByRole("alert")).toHaveTextContent("do not have permission")
  })
})

const MIRA = {
  session_participant_id: "p1",
  character_id: "c9",
  character_name: "Mira",
  character_kind: "npc",
  participation_role: "npc",
  added_at: "2026-10-12T19:00:00Z",
  removed_at: null,
}
const ENCOUNTERS = "/campaigns/mundivita/authoring/encounters?session_id=s1"

const rosterRow = async (name: string): Promise<HTMLElement> =>
  (await screen.findAllByRole("link", { name }))[0]!.closest("li")!

const navLinks = (name: string) =>
  within(screen.getByRole("navigation", { name })).getAllByRole("link").map((l) => l.textContent)

describe("stages and sections", () => {
  it("shows each stage's own sections in its local menu", async () => {
    server.on("GET", S, { body: playing() })
    openApp(`${RUN}?section=log`)
    await screen.findByRole("heading", { level: 1, name: "Run: The Hollow Road" })
    expect(navLinks("Session stages")).toEqual(["1. Prepare", "2. Run session", "3. Wrap up"])
    expect(navLinks("Run session sections")).toEqual(["Session log", "Travel", "Award item", "Encounters"])
    expect(screen.queryByRole("navigation", { name: "Prepare sections" })).toBeNull()

    fireEvent.click(screen.getByRole("link", { name: "1. Prepare" }))
    expect(navLinks("Prepare sections")).toEqual(["Participants", "Encounter preparation"])
    expect(screen.queryByRole("navigation", { name: "Run session sections" })).toBeNull()

    fireEvent.click(screen.getByRole("link", { name: "3. Wrap up" }))
    expect(navLinks("Wrap up sections")).toEqual(["Session review", "End session"])
    expect(screen.getByRole("link", { name: "3. Wrap up" })).toHaveAttribute("aria-current", "step")
  })

  it("displays one section at a time and marks it current", async () => {
    server.on("GET", S, { body: playing() })
    server.on("GET", "/campaigns/mundivita/parties", { body: { can_create: true, items: [] } })
    openApp(`${RUN}?section=log`)
    expect(await screen.findByRole("region", { name: "Session log" })).toBeVisible()
    expect(screen.queryByRole("region", { name: "Travel" })).toBeNull()
    expect(screen.queryByRole("region", { name: "Participants" })).toBeNull()
    fireEvent.click(screen.getByRole("link", { name: "Travel" }))
    expect(await screen.findByRole("region", { name: "Travel" })).toBeVisible()
    expect(screen.queryByRole("region", { name: "Session log" })).toBeNull()
    expect(screen.getByRole("link", { name: "Travel" })).toHaveAttribute("aria-current", "page")
  })

  it("leaves focus on the section heading after a section or stage change", async () => {
    server.on("GET", S, { body: playing() })
    server.on("GET", "/campaigns/mundivita/parties", { body: { can_create: true, items: [] } })
    openApp(`${RUN}?section=log`)
    await screen.findByRole("region", { name: "Session log" })
    for (const [link, heading] of [["Travel", "Travel"], ["Session log", "Session log"], ["1. Prepare", "Participants"]] as const) {
      fireEvent.click(screen.getByRole("link", { name: link }))
      const target = await screen.findByRole("heading", { level: 2, name: heading })
      await waitFor(() => expect(target).toHaveFocus())
      // The page arrival must not take it back once the navigation has settled.
      await act(() => new Promise((resolve) => setTimeout(resolve, 50)))
      expect(target).toHaveFocus()
    }
  })

  it.each([
    ["unscheduled", { play_status: "unscheduled" }, "?section=participants", "Participants"],
    ["scheduled", {}, "?section=participants", "Participants"],
    ["in progress", { play_status: "in_progress", available_actions: ["log", "end"] }, "?section=log", "Session log"],
    [
      "completed",
      { play_status: "completed", available_actions: ["update", "archive"] },
      "?section=review",
      "Session review",
    ],
    ["archived", { status_code: "archived", available_actions: ["restore"] }, "?section=review", "Session review"],
  ])("opens a %s session on the right section, replacing the address", async (_name, extra, search, heading) => {
    server.on("GET", S, { body: session(extra) })
    const { router } = openApp(RUN)
    expect(await screen.findByRole("region", { name: heading })).toBeVisible()
    await waitFor(() => expect(router.state.location.search).toBe(search))
    expect(router.state.historyAction).toBe("REPLACE")
  })

  it("normalises an unknown section without adding a history entry", async () => {
    server.on("GET", S, { body: playing() })
    const { router } = openApp(`${RUN}?section=bogus`)
    expect(await screen.findByRole("region", { name: "Session log" })).toBeVisible()
    await waitFor(() => expect(router.state.location.search).toBe("?section=log"))
    expect(router.state.historyAction).toBe("REPLACE")
  })

  it("opens a deep link to a section after the session loads", async () => {
    server.on("GET", S, { body: playing() })
    server.on("GET", "/campaigns/mundivita/parties", { body: { can_create: true, items: [] } })
    openApp(`${RUN}?section=travel`)
    expect(screen.queryByRole("region", { name: "Travel" })).toBeNull()
    expect(await screen.findByRole("form", { name: "Record travel" })).toBeVisible()
    expect(screen.getByRole("link", { name: "2. Run session" })).toHaveAttribute("aria-current", "step")
  })

  it("makes no request that changes anything when moving between stages and sections", async () => {
    server.on("GET", S, { body: session() })
    openApp(`${RUN}?section=participants`)
    await screen.findByRole("region", { name: "Participants" })
    for (const name of ["2. Run session", "3. Wrap up", "End session", "Session review", "1. Prepare", "Encounter preparation"]) {
      fireEvent.click(screen.getByRole("link", { name }))
    }
    expect(server.callsTo("POST", /./)).toHaveLength(0)
    expect(server.callsTo("PUT", /./)).toHaveLength(0)
    expect(server.callsTo("PATCH", /./)).toHaveLength(0)
    expect(server.callsTo("DELETE", /./)).toHaveLength(0)
    expect(screen.getByText("Scheduled")).toBeInTheDocument()
  })

  it("keeps drafts and each stage's section across stage changes, Back and Forward", async () => {
    server.on("GET", S, { body: playing({ participants: [MIRA] }) })
    server.on("GET", "/campaigns/mundivita/parties", { body: { can_create: true, items: [] } })
    const { router } = openApp(`${RUN}?section=log`)
    fireEvent.change(await screen.findByLabelText(/What happened/), { target: { value: "Half written" } })
    fireEvent.change(screen.getByLabelText("GM notes"), { target: { value: "Secret" } })

    fireEvent.click(screen.getByRole("link", { name: "Travel" }))
    fireEvent.click(screen.getByRole("link", { name: "1. Prepare" }))
    expect(await screen.findByRole("region", { name: "Participants" })).toBeVisible()
    fireEvent.click(screen.getByRole("link", { name: "2. Run session" }))
    // The stage reopens on the section last used in it.
    expect(await screen.findByRole("region", { name: "Travel" })).toBeVisible()
    fireEvent.click(screen.getByRole("link", { name: "Session log" }))
    expect(screen.getByLabelText(/What happened/)).toHaveValue("Half written")
    expect(screen.getByLabelText("GM notes")).toHaveValue("Secret")

    await act(async () => {
      await router.navigate(-1)
    })
    expect(router.state.location.search).toBe("?section=travel")
    await act(async () => {
      await router.navigate(-3)
    })
    expect(router.state.location.search).toBe("?section=log")
    expect(screen.getByLabelText(/What happened/)).toHaveValue("Half written")
    expect(server.callsTo("POST", /./)).toHaveLength(0)
  })

  it("keeps an unfinished participant choice while another stage is shown", async () => {
    server.on("GET", S, { body: session() })
    openApp(`${RUN}?section=participants`)
    fireEvent.focus(await screen.findByRole("combobox", { name: "Character" }))
    fireEvent.click(await screen.findByRole("option", { name: /Cael/ }))
    fireEvent.change(screen.getByRole("combobox", { name: "Role" }), { target: { value: "guest" } })
    fireEvent.click(screen.getByRole("link", { name: "3. Wrap up" }))
    fireEvent.click(screen.getByRole("link", { name: "1. Prepare" }))
    expect(screen.getByRole("combobox", { name: "Character" })).toHaveValue("Cael")
    expect(screen.getByRole("combobox", { name: "Role" })).toHaveValue("guest")
  })

  it("offers Advance and Correct time only in the Run stage and keeps a half-entered time", async () => {
    server.on("GET", S, { body: playing() })
    openApp(`${RUN}?section=log`)
    expect(await screen.findByText("Now: Year 1")).toBeInTheDocument()
    expect(screen.getByRole("heading", { name: "Campaign time (in-world)" })).toBeInTheDocument()
    fireEvent.click(await screen.findByRole("button", { name: "Advance time" }))
    fireEvent.change(await screen.findByRole("combobox", { name: /Advance to/ }), { target: { value: "t2" } })

    fireEvent.click(screen.getByRole("link", { name: "1. Prepare" }))
    expect(screen.getByText("Now: Year 1")).toBeInTheDocument()
    expect(screen.queryByRole("button", { name: "Advance time" })).toBeNull()
    expect(screen.queryByRole("button", { name: "Correct time" })).toBeNull()
    expect(screen.queryByRole("combobox", { name: /Advance to/ })).toBeNull()

    fireEvent.click(screen.getByRole("link", { name: "2. Run session" }))
    expect(screen.getByRole("combobox", { name: /Advance to/ })).toHaveValue("t2")
    expect(server.callsTo("POST", /./)).toHaveLength(0)
  })

  it("labels real-world times as such", async () => {
    server.on("GET", S, { body: playing() })
    openApp(`${RUN}?section=log`)
    expect((await screen.findAllByText(/Real-world start:/)).length).toBeGreaterThan(0)
  })

  describe("breadcrumb", () => {
    it("links Sessions and the session, and names the current page", async () => {
      server.on("GET", S, { body: playing() })
      openApp(`${RUN}?section=travel`)
      const crumbs = await screen.findByRole("navigation", { name: "Breadcrumb" })
      await within(crumbs).findByRole("link", { name: "The Hollow Road" })
      expect(within(crumbs).getByRole("link", { name: "Sessions" })).toHaveAttribute("href", "/app/mundivita/sessions")
      expect(within(crumbs).getByRole("link", { name: "The Hollow Road" })).toHaveAttribute(
        "href",
        "/app/mundivita/sessions/s1",
      )
      expect(within(crumbs).getByText("Run session")).toHaveAttribute("aria-current", "page")
      expect(within(crumbs).queryByRole("link", { name: "Run session" })).toBeNull()
      expect(within(crumbs).queryByText(/Travel/)).toBeNull()
    })

    it("does not show an identifier when the session is unavailable", async () => {
      server.on("GET", S, { status: 404, body: { error: { code: "not_found", message: "m", correlation_id: "c" } } })
      openApp(RUN)
      await screen.findByRole("alert")
      const crumbs = screen.getByRole("navigation", { name: "Breadcrumb" })
      // No name was read, so the session ancestor is the generic noun, never its identifier.
      expect(within(crumbs).getByRole("link", { name: "Session" })).toHaveAttribute("href", "/app/mundivita/sessions/s1")
      expect(within(crumbs).queryByText(/s1/)).toBeNull()
      expect(within(crumbs).getAllByRole("link")).toHaveLength(2)
    })

    it("reaches the session list route", async () => {
      server.on("GET", S, { body: playing() })
      const { router } = openApp(`${RUN}?section=log`)
      const crumbs = await screen.findByRole("navigation", { name: "Breadcrumb" })
      fireEvent.click(within(crumbs).getByRole("link", { name: "Sessions" }))
      await waitFor(() => expect(router.state.location.pathname).toBe("/app/mundivita/sessions"))
    })
  })

  describe("lifecycle and permissions", () => {
    it("explains why a scheduled session cannot be played yet and offers Start only in Run", async () => {
      server.on("GET", S, { body: session() })
      server.on("GET", "/campaigns/mundivita/parties", { body: { can_create: true, items: [] } })
      openApp(`${RUN}?section=participants`)
      expect(await screen.findByText("When the table is ready, go to Run session to start.")).toBeVisible()
      expect(screen.queryByRole("button", { name: "Start session" })).toBeNull()
      fireEvent.click(screen.getByRole("link", { name: "2. Run session" }))
      expect(screen.getByRole("button", { name: "Start session" })).toBeVisible()
      expect(
        within(screen.getByRole("region", { name: "Session log" })).getByText("Start the session to record entries."),
      ).toBeVisible()
      expect(screen.queryByRole("button", { name: "Record entry" })).toBeNull()
      fireEvent.click(screen.getByRole("link", { name: "Travel" }))
      expect(
        within(screen.getByRole("region", { name: "Travel" })).getByText("Start the session to record travel."),
      ).toBeVisible()
      expect(screen.queryByRole("form", { name: "Record travel" })).toBeNull()
      expect(server.callsTo("POST", /./)).toHaveLength(0)
    })

    it("shows a completed session read-only, with reasons", async () => {
      server.on("GET", S, {
        body: session({
          play_status: "completed",
          ended_at: "2026-10-12T22:00:00Z",
          available_actions: ["update", "archive"],
          participants: [MIRA],
        }),
      })
      openApp(`${RUN}?section=log`)
      const log = await screen.findByRole("region", { name: "Session log" })
      expect(within(log).getByText("This session has ended, so you can no longer record entries.")).toBeVisible()
      expect(screen.queryByRole("button", { name: "Record entry" })).toBeNull()
      fireEvent.click(screen.getByRole("link", { name: "3. Wrap up" }))
      fireEvent.click(screen.getByRole("link", { name: "End session" }))
      expect(within(screen.getByRole("region", { name: "End session" })).getByText("This session has ended.")).toBeVisible()
      expect(screen.queryByRole("button", { name: "End session" })).toBeNull()
      fireEvent.click(screen.getByRole("link", { name: "1. Prepare" }))
      expect(
        within(screen.getByRole("region", { name: "Participants" })).getByText("Participants can't be changed after the session ends."),
      ).toBeVisible()
    })

    it("keeps public text and GM notes apart, with their audience hints", async () => {
      server.on("GET", S, { body: playing() })
      openApp(`${RUN}?section=log`)
      const entry = await screen.findByLabelText(/What happened/)
      expect(entry).toHaveAccessibleDescription("Visible to everyone in the campaign.")
      expect(screen.getByLabelText("GM notes")).toHaveAccessibleDescription(
        "Visible only to people who can edit canon.",
      )
    })

    it("records an entry with an optional time", async () => {
      server.on("GET", S, { body: playing() })
      server.on("POST", `${S}/log`, {
        status: 201,
        body: { session_id: "s1", row_version: 3, changed: true, event_id: "ev1" },
      })
      openApp(`${RUN}?section=log`)
      fireEvent.change(await screen.findByLabelText(/What happened/), { target: { value: "Dawn breaks." } })
      fireEvent.change(await screen.findByRole("combobox", { name: /When/ }), { target: { value: "t2" } })
      fireEvent.click(screen.getByRole("button", { name: "Record entry" }))
      await waitFor(() => expect(server.callsTo("POST", `${S}/log`)).toHaveLength(1))
      expect(server.callsTo("POST", `${S}/log`)[0]!.body).toEqual({
        entry: "Dawn breaks.",
        details: null,
        world_time_id: "t2",
      })
    })

    it("keeps End session behind its confirmation and leaves the session running on cancel", async () => {
      server.on("GET", S, { body: playing() })
      openApp(`${RUN}?section=end`)
      expect(screen.queryByRole("dialog")).toBeNull()
      fireEvent.click(await screen.findByRole("button", { name: "End session" }))
      const dialog = await screen.findByRole("dialog", { name: "End this session?" })
      fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }))
      await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull())
      expect(server.callsTo("POST", /./)).toHaveLength(0)
      expect(screen.getByText("In progress")).toBeInTheDocument()
    })

    it("offers a link to the review after the session ends, without moving the user", async () => {
      let state = playing()
      server.on("GET", S, () => ({ body: state }))
      server.on("POST", `${S}/end`, () => {
        state = session({
          play_status: "completed",
          ended_at: "2026-10-12T22:00:00Z",
          available_actions: ["update", "archive"],
        })
        return { body: { session_id: "s1", row_version: 4, changed: true } }
      })
      const { router } = openApp(`${RUN}?section=end`)
      fireEvent.click(await screen.findByRole("button", { name: "End session" }))
      const dialog = await screen.findByRole("dialog")
      fireEvent.click(within(dialog).getByRole("button", { name: "End session" }))
      const link = await screen.findByRole("link", { name: "Go to the session review" })
      expect(router.state.location.search).toBe("?section=end")
      fireEvent.click(link)
      expect(router.state.location.search).toBe("?section=review")
    })

    it("offers a link to the log after Start, without moving the user", async () => {
      let state = session()
      server.on("GET", S, () => ({ body: state }))
      server.on("POST", `${S}/start`, () => {
        state = playing({ row_version: 4 })
        return { body: { session_id: "s1", row_version: 4, changed: true } }
      })
      const { router } = openApp(`${RUN}?section=travel`)
      fireEvent.click(await screen.findByRole("button", { name: "Start session" }))
      expect(await screen.findByRole("link", { name: "Go to the session log" })).toBeVisible()
      expect(router.state.location.search).toBe("?section=travel")
    })
  })

  describe("operations from their new sections", () => {
    it("records travel for a whole party", async () => {
      server.on("GET", S, { body: playing({ participants: [MIRA] }) })
      server.on("GET", "/campaigns/mundivita/parties", {
        body: {
          can_create: true,
          items: [{ party_id: "pa1", name: "The Company", description: null, lifecycle_status: "active", row_version: 1 }],
        },
      })
      server.on("GET", /authoring\/routes\?location_id=/, { body: { items: [] } })
      server.on("POST", `${S}/travel`, {
        body: { destination_location_id: "c1", session_id: "s1", changed: true, moved: ["c9"], already_there: [], event_id: "ev9" },
      })
      openApp(`${RUN}?section=travel`)
      const form = await screen.findByRole("form", { name: "Record travel" })
      fireEvent.focus(within(form).getByRole("combobox", { name: "Destination" }))
      fireEvent.click(await within(form).findByRole("option", { name: /Cael/ }))
      fireEvent.change(await within(form).findByRole("combobox", { name: "Add a party" }), { target: { value: "pa1" } })
      fireEvent.click(within(form).getByRole("button", { name: "Record travel" }))
      await waitFor(() => expect(server.callsTo("POST", `${S}/travel`)).toHaveLength(1))
      expect(server.callsTo("POST", `${S}/travel`)[0]!.body).toEqual({
        destination_location_id: "c1",
        character_ids: [],
        party_id: "pa1",
        route_id: null,
        world_time_id: null,
        note: null,
      })
    })

    it("offers the present participants as individual travelers", async () => {
      server.on("GET", S, { body: playing({ participants: [MIRA] }) })
      server.on("GET", "/campaigns/mundivita/parties", { body: { can_create: true, items: [] } })
      openApp(`${RUN}?section=travel`)
      const form = await screen.findByRole("form", { name: "Record travel" })
      expect(within(form).getByRole("checkbox", { name: "Mira" })).toBeVisible()
    })

    it("awards an item to a present participant", async () => {
      server.on("GET", S, { body: playing({ participants: [MIRA] }) })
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
      server.on("GET", "/campaigns/mundivita/authoring/items/i1", { body: { last_event_id: "ev3" } })
      server.on("POST", /campaigns\/mundivita\/items\/i1\/award/, { body: { item_instance_id: "i1" } })
      openApp(`${RUN}?section=award-item`)
      fireEvent.change(await screen.findByRole("combobox", { name: "Item" }), { target: { value: "i1" } })
      fireEvent.change(screen.getByRole("combobox", { name: "Award to" }), { target: { value: "c9" } })
      fireEvent.click(screen.getByRole("radio", { name: "Leave ownership as it is" })) // the intent has no default
      fireEvent.click(screen.getByRole("button", { name: "Award item" }))
      await waitFor(() => expect(server.callsTo("POST", /campaigns\/mundivita\/items\/i1\/award/)).toHaveLength(1))
      expect(server.callsTo("POST", /campaigns\/mundivita\/items\/i1\/award/)[0]!.body).toMatchObject({
        expected_last_event_id: "ev3",
        holder_entity_id: "c9",
        ownership: "unchanged",
      })
    })
  })

  describe("encounters and review", () => {
    const encounters = {
      items: [
        { encounter_id: "e1", status: "pending", summary: "Ambush", location_name: null, participant_count: 2 },
        { encounter_id: "e2", status: "active", summary: "Bridge fight", location_name: "Stonebridge", participant_count: 3 },
      ],
    }

    it("splits prepared and started encounters between Prepare and Run", async () => {
      server.on("GET", S, { body: playing() })
      server.on("GET", ENCOUNTERS, { body: encounters })
      openApp(`${RUN}?section=encounter-prep`)
      const prep = await screen.findByRole("region", { name: "Encounter preparation" })
      expect(await within(prep).findByRole("link", { name: "Ambush" })).toHaveAttribute(
        "href",
        "/app/mundivita/sessions/s1/encounters/e1",
      )
      expect(within(prep).queryByRole("link", { name: "Bridge fight" })).toBeNull()
      expect(within(prep).getByRole("link", { name: "Prepare an encounter" })).toHaveAttribute(
        "href",
        "/app/mundivita/sessions/s1/encounters/new",
      )
      fireEvent.click(within(prep).getByRole("link", { name: /started or finished/ }))
      const run = await screen.findByRole("region", { name: "Encounters" })
      expect(within(run).getByRole("link", { name: "Bridge fight" })).toBeVisible()
      expect(within(run).queryByRole("link", { name: "Ambush" })).toBeNull()
    })

    it("allows preparing encounters before the session starts", async () => {
      server.on("GET", S, { body: session() })
      openApp(`${RUN}?section=encounter-prep`)
      const prep = await screen.findByRole("region", { name: "Encounter preparation" })
      expect(await within(prep).findByRole("link", { name: "Prepare an encounter" })).toBeVisible()
    })

    it("does not offer encounter preparation once the session has ended", async () => {
      server.on("GET", S, {
        body: session({ play_status: "completed", available_actions: ["update", "archive"] }),
      })
      openApp(`${RUN}?section=encounter-prep`)
      const prep = await screen.findByRole("region", { name: "Encounter preparation" })
      expect(within(prep).getByText(/can no longer be prepared/)).toBeVisible()
      expect(within(prep).queryByRole("link", { name: "Prepare an encounter" })).toBeNull()
    })

    it("reports an encounter list that cannot load", async () => {
      server.on("GET", S, { body: playing() })
      server.on("GET", ENCOUNTERS, { status: 500 })
      openApp(`${RUN}?section=encounters`)
      const run = await screen.findByRole("region", { name: "Encounters" })
      expect(await within(run).findByRole("alert")).toHaveTextContent("The list of encounters could not be loaded.")
    })

    it("reviews the session and links only to sections that are offered", async () => {
      server.on("GET", S, {
        body: playing({
          participants: [MIRA],
          summary: "Into the hollow.",
          events: [
            {
              event_id: "ev1",
              name: "The party enters the crypt.",
              summary: null,
              event_type_code: "session_narrative",
              event_status_code: "recorded",
              world_time_id: "t1",
              details: "Trapped door",
            },
          ],
        }),
      })
      server.on("GET", ENCOUNTERS, { body: encounters })
      openApp(`${RUN}?section=review`)
      const review = await screen.findByRole("region", { name: "Session review" })
      expect(within(review).getByText("Recap: Into the hollow.")).toBeVisible()
      const mira = within(review).getByRole("link", { name: "Mira" }).closest("li")!
      expect(mira).toHaveTextContent("Mira (NPC; role: NPC). Present.")
      expect(within(mira).getByRole("link", { name: "Mira" })).toHaveAttribute("href", "/app/mundivita/characters/c9")
      expect(within(review).queryByRole("button", { name: "Remove Mira" })).toBeNull()
      expect(within(review).getByRole("link", { name: "The party enters the crypt." })).toHaveAttribute(
        "href",
        "/app/mundivita/events/ev1",
      )
      // The page is editors-only, so the review shows each entry's GM notes as the log does.
      expect(within(review).getByText("GM notes: Trapped door")).toBeVisible()
      expect(within(review).getByRole("link", { name: "Change participants" })).toHaveAttribute(
        "href",
        expect.stringMatching(/\?section=participants$/),
      )
      expect(within(review).getByRole("link", { name: "Add to the log" })).toHaveAttribute("href", expect.stringMatching(/\?section=log$/))
      expect(await within(review).findByText("1 prepared, 1 started or finished.")).toBeVisible()
      expect(within(review).getByRole("link", { name: "Edit session details" })).toHaveAttribute(
        "href",
        "/app/mundivita/sessions/s1",
      )
    })

    it("replaces go-to links with reasons when the session cannot be changed", async () => {
      server.on("GET", S, {
        body: session({ play_status: "completed", available_actions: ["update", "archive"] }),
      })
      openApp(RUN)
      const review = await screen.findByRole("region", { name: "Session review" })
      expect(within(review).queryByRole("link", { name: "Add to the log" })).toBeNull()
      expect(within(review).queryByRole("link", { name: "Change participants" })).toBeNull()
      expect(within(review).getByText("This session has ended, so you can no longer record entries.")).toBeVisible()
      expect(within(review).getByText("Participants can't be changed now.")).toBeVisible()
    })
  })

  it("shows an unavailable session without stage controls", async () => {
    server.on("GET", S, { status: 404, body: { error: { code: "not_found", message: "m", correlation_id: "c" } } })
    openApp(RUN)
    expect(await screen.findByRole("alert")).toHaveTextContent("is not available, or you can no longer access it")
    expect(screen.queryByRole("navigation", { name: "Session stages" })).toBeNull()
  })

  it("shows no stage controls to a member who cannot edit canon", async () => {
    openApp(RUN, ["campaign.view"])
    expect(await screen.findByRole("alert")).toHaveTextContent("do not have permission")
    expect(screen.queryByRole("navigation", { name: "Session stages" })).toBeNull()
  })
})

const TRAVEL_EVENT = {
  event_id: "ev7",
  name: "Characters traveled",
  summary: null,
  event_type_code: "characters_traveled",
  event_status_code: "recorded",
  world_time_id: "t1",
  details: "GM only: ambush ahead",
  world_time: "Year 1, Day 3",
}
const TRAVEL_ENTRY = {
  event_id: "ev7",
  world_time_id: "t1",
  world_time: "Year 1, Day 3",
  note: "GM only: ambush ahead",
  legs: [
    {
      traveler: { entity_id: "c9", name: "Aldric" },
      from: { state: "named", entity_id: "l1", name: "Northmark" },
      to: { state: "named", entity_id: "l3", name: "Southmark" },
    },
    {
      traveler: { entity_id: "c8", name: "Mira" },
      from: { state: "named", entity_id: "l1", name: "Northmark" },
      to: { state: "named", entity_id: "l3", name: "Southmark" },
    },
    {
      traveler: { entity_id: "c7", name: "Tovin" },
      from: { state: "named", entity_id: "l2", name: "Eastwatch" },
      to: { state: "named", entity_id: "l3", name: "Southmark" },
    },
    {
      traveler: { entity_id: "c6", name: "Newcomer" },
      from: { state: "unrecorded" },
      to: { state: "unavailable" },
    },
  ],
}
const withTravel = (extra: Record<string, unknown> = {}) =>
  playing({ participants: [MIRA], events: [TRAVEL_EVENT], travel: [TRAVEL_ENTRY], ...extra })

const TRAVEL_RECEIPT = {
  destination_location_id: "c1",
  session_id: "s1",
  changed: true,
  moved: ["c9"],
  already_there: [],
  event_id: "ev7",
}

async function recordTravelFor(name: string) {
  const form = await screen.findByRole("form", { name: "Record travel" })
  fireEvent.focus(within(form).getByRole("combobox", { name: "Destination" }))
  fireEvent.click(await within(form).findByRole("option", { name: /Cael/ }))
  fireEvent.click(within(form).getByRole("checkbox", { name }))
  return form
}

describe("travel in the session", () => {
  it("shows a travel entry in the log with grouped journeys, time and the GM note", async () => {
    server.on("GET", S, { body: withTravel() })
    server.on("GET", "/campaigns/mundivita/parties", { body: { can_create: true, items: [] } })
    openApp(`${RUN}?section=log`)
    const log = await screen.findByRole("list", { name: "Session log" })
    expect(within(log).getByRole("link", { name: "Travel" })).toHaveAttribute("href", "/app/mundivita/events/ev7")
    expect(within(log).getByText("In-world: Year 1, Day 3")).toBeVisible()
    // Differing origins stay on their own lines; nothing claims one common origin.
    expect(within(log).getByText("Aldric, Mira: Northmark to Southmark")).toBeVisible()
    expect(within(log).getByText("Tovin: Eastwatch to Southmark")).toBeVisible()
    expect(
      within(log).getByText("Newcomer: arrived at A place you cannot see (no earlier location recorded)"),
    ).toBeVisible()
    expect(within(log).getByText("GM notes: GM only: ambush ahead")).toBeVisible()
  })

  it("shows the same history under the Travel form and in the review", async () => {
    server.on("GET", S, { body: withTravel() })
    server.on("GET", "/campaigns/mundivita/parties", { body: { can_create: true, items: [] } })
    openApp(`${RUN}?section=travel`)
    const history = await screen.findByRole("list", { name: "Travel in this session" })
    expect(within(history).getByText("Tovin: Eastwatch to Southmark")).toBeVisible()
    fireEvent.click(screen.getByRole("link", { name: "3. Wrap up" }))
    const review = await screen.findByRole("region", { name: "Session review" })
    expect(within(review).getByRole("heading", { name: "Travel (1)" })).toBeInTheDocument()
    expect(within(review).getByRole("link", { name: "Record travel" })).toHaveAttribute(
      "href",
      expect.stringMatching(/\?section=travel$/),
    )
    expect(within(review).getByText(/before travel was linked to sessions is not listed here/)).toBeInTheDocument()
  })

  it("keeps the travel history readable, without the form, once the session has ended", async () => {
    server.on("GET", S, {
      body: withTravel({ play_status: "completed", available_actions: ["update", "archive"] }),
    })
    openApp(`${RUN}?section=travel`)
    const travel = await screen.findByRole("region", { name: "Travel" })
    expect(within(travel).getByText("This session has ended, so you can no longer record travel.")).toBeVisible()
    expect(within(travel).queryByRole("form", { name: "Record travel" })).toBeNull()
    expect(within(travel).getByText("Tovin: Eastwatch to Southmark")).toBeVisible()
    fireEvent.click(screen.getByRole("link", { name: "3. Wrap up" }))
    const review = await screen.findByRole("region", { name: "Session review" })
    expect(within(review).queryByRole("link", { name: "Record travel" })).toBeNull()
    const reviewTravel = within(review).getByRole("list", { name: "Travel in this session" })
    expect(within(reviewTravel).getByText("Tovin: Eastwatch to Southmark")).toBeInTheDocument()
  })

  it("refreshes the session after travel without resetting the log draft", async () => {
    let state = playing({ participants: [MIRA] })
    server.on("GET", S, () => ({ body: state }))
    server.on("GET", "/campaigns/mundivita/parties", { body: { can_create: true, items: [] } })
    server.on("GET", /authoring\/routes\?location_id=/, { body: { items: [] } })
    server.on("POST", `${S}/travel`, () => {
      state = withTravel()
      return { body: TRAVEL_RECEIPT }
    })
    openApp(`${RUN}?section=log`)
    fireEvent.change(await screen.findByLabelText(/What happened/), { target: { value: "Half written" } })
    fireEvent.change(screen.getByLabelText("GM notes"), { target: { value: "Secret" } })
    fireEvent.click(screen.getByRole("link", { name: "Travel" }))
    const form = await recordTravelFor("Mira")
    fireEvent.click(within(form).getByRole("button", { name: "Record travel" }))
    expect(await screen.findByRole("list", { name: "Travel in this session" })).toBeVisible()
    await waitFor(() => expect(screen.getByTestId("authoring-announcer")).toHaveTextContent("1 traveler arrived"))
    expect(server.callsTo("GET", S).length).toBeGreaterThan(1)
    fireEvent.click(screen.getByRole("link", { name: "Session log" }))
    expect(screen.getByLabelText(/What happened/)).toHaveValue("Half written")
    expect(screen.getByLabelText("GM notes")).toHaveValue("Secret")
  })

  it("keeps the page and its drafts when a refresh fails, and offers Try again", async () => {
    let fail = false
    server.on("GET", S, () =>
      fail
        ? { status: 500, body: { error: { code: "server_error", message: "m", correlation_id: "c" } } }
        : { body: playing({ participants: [MIRA] }) },
    )
    server.on("GET", "/campaigns/mundivita/parties", { body: { can_create: true, items: [] } })
    server.on("GET", /authoring\/routes\?location_id=/, { body: { items: [] } })
    server.on("POST", `${S}/travel`, { body: TRAVEL_RECEIPT })
    openApp(`${RUN}?section=log`)
    fireEvent.change(await screen.findByLabelText(/What happened/), { target: { value: "Half written" } })
    fireEvent.click(screen.getByRole("link", { name: "Travel" }))
    const form = await recordTravelFor("Mira")
    fail = true
    fireEvent.click(within(form).getByRole("button", { name: "Record travel" }))
    expect(await screen.findByText(/The latest session data could not be loaded/)).toBeVisible()
    expect(screen.getByText(/Do not record this journey again/)).toBeVisible()
    expect(screen.queryByText(/is not available, or you can no longer access it/)).toBeNull()
    fail = false
    fireEvent.click(screen.getByRole("button", { name: "Try again" }))
    await waitFor(() => expect(screen.queryByText(/The latest session data could not be loaded/)).toBeNull())
    fireEvent.click(screen.getByRole("link", { name: "Session log" }))
    expect(screen.getByLabelText(/What happened/)).toHaveValue("Half written")
  })
})

describe("unresolved writes and retained session data", () => {
  it("reports a confirmed start whose session re-read fails, holds Start, and announces it only once the session is read", async () => {
    let state = session()
    let failRead = false
    server.on("GET", S, () => (failRead ? { status: 500, body: {} } : { body: state }))
    server.on("POST", `${S}/start`, () => {
      state = playing({ row_version: 4 })
      failRead = true
      return { body: { session_id: "s1", row_version: 4, changed: true } }
    })
    openApp(`${RUN}?section=log`)
    fireEvent.click(await screen.findByRole("button", { name: "Start session" }))
    expect(await screen.findByText(/Session started\. The latest session could not be loaded/)).toBeInTheDocument()
    // The page still shows the unstarted session: not "In progress", no link to the log, nothing
    // announced as done, and Start (which names version 3) is held.
    expect(screen.getByText("Scheduled")).toBeInTheDocument()
    expect(screen.queryByRole("link", { name: "Go to the session log" })).toBeNull()
    expect(screen.getByTestId("authoring-announcer")).not.toHaveTextContent(/^Session started/)
    expect(screen.getByRole("button", { name: "Start session" })).toBeDisabled()
    expect(server.callsTo("POST", `${S}/start`)).toHaveLength(1)

    failRead = false
    fireEvent.click(screen.getByRole("button", { name: "Try again" }))
    expect(await screen.findByText("In progress")).toBeInTheDocument()
    expect(await screen.findByRole("link", { name: "Go to the session log" })).toBeVisible()
    await waitFor(() => expect(screen.getByTestId("authoring-announcer")).toHaveTextContent("Session started"))
    expect(screen.queryByRole("button", { name: "Start session" })).toBeNull()
    expect(server.callsTo("POST", `${S}/start`)).toHaveLength(1)
  })

  it("reports a confirmed end whose session re-read fails, holds End, and announces it only once the session is read", async () => {
    let state = playing()
    let failRead = false
    server.on("GET", S, () => (failRead ? { status: 500, body: {} } : { body: state }))
    server.on("POST", `${S}/end`, () => {
      state = session({ play_status: "completed", ended_at: "2026-10-12T22:00:00Z", row_version: 4, available_actions: ["update", "archive"] })
      failRead = true
      return { body: { session_id: "s1", row_version: 4, changed: true } }
    })
    openApp(`${RUN}?section=end`)
    fireEvent.click(await screen.findByRole("button", { name: "End session" }))
    const dialog = await screen.findByRole("dialog", { name: "End this session?" })
    fireEvent.click(within(dialog).getByRole("button", { name: "End session" }))
    expect(await screen.findByText(/Session ended\. The latest session could not be loaded/)).toBeInTheDocument()
    expect(screen.getByText("In progress")).toBeInTheDocument()
    expect(screen.queryByRole("link", { name: "Go to the session review" })).toBeNull()
    expect(screen.getByTestId("authoring-announcer")).not.toHaveTextContent(/^Session ended/)
    expect(screen.getByRole("button", { name: "End session" })).toBeDisabled()

    failRead = false
    fireEvent.click(screen.getByRole("button", { name: "Try again" }))
    expect(await screen.findByRole("link", { name: "Go to the session review" })).toBeVisible()
    await waitFor(() => expect(screen.getByTestId("authoring-announcer")).toHaveTextContent("Session ended"))
    expect(server.callsTo("POST", `${S}/end`)).toHaveLength(1)
  })

  it("reports a recorded log entry whose session re-read fails, and announces it only once the session is read", async () => {
    let state = playing()
    let failRead = false
    server.on("GET", S, () => (failRead ? { status: 500, body: {} } : { body: state }))
    server.on("POST", `${S}/log`, () => {
      state = playing({ events: [{ event_id: "ev1", name: "Dawn breaks.", world_time: "Year 1", details: null }] })
      failRead = true
      return { status: 201, body: { session_id: "s1", row_version: 3, changed: true, event_id: "ev1" } }
    })
    openApp(`${RUN}?section=log`)
    fireEvent.change(await screen.findByLabelText(/What happened/), { target: { value: "Dawn breaks." } })
    fireEvent.click(screen.getByRole("button", { name: "Record entry" }))
    expect(await screen.findByText(/Entry recorded\. The latest session log could not be loaded/)).toBeInTheDocument()
    expect(screen.getByTestId("authoring-announcer")).not.toHaveTextContent(/^Entry recorded/)
    // Recorded once and the draft that was recorded is cleared, so it is not typed and sent again.
    expect(screen.getByLabelText(/What happened/)).toHaveValue("")
    expect(server.callsTo("POST", `${S}/log`)).toHaveLength(1)

    failRead = false
    fireEvent.click(screen.getByRole("button", { name: "Try again" }))
    await waitFor(() => expect(screen.getByTestId("authoring-announcer")).toHaveTextContent("Entry recorded"))
    expect(screen.queryByText(/The latest session (data|log) could not be loaded/)).toBeNull()
    expect(server.callsTo("POST", `${S}/log`)).toHaveLength(1)
  })

  const ENTRY = { event_id: "ev1", name: "Original entry", summary: null, event_type_code: "session_narrative", event_status_code: "recorded", world_time_id: "t1", details: null }

  it("confirms a log entry whose answer was lost before edited text can become a second entry", async () => {
    // The server committed the entry, then the answer was lost.
    let state = playing()
    let posts = 0
    server.on("GET", S, () => ({ body: state }))
    server.on("POST", `${S}/log`, () => {
      posts += 1
      if (posts === 1) {
        state = playing({ events: [ENTRY] })
        return { networkError: true }
      }
      // The same key replays the original receipt; no second event exists.
      return { status: 201, body: { session_id: "s1", row_version: 3, changed: true, event_id: "ev1" } }
    })
    openApp(RUN)
    fireEvent.change(await screen.findByLabelText(/What happened/), { target: { value: "Original entry" } })
    fireEvent.click(screen.getByRole("button", { name: "Record entry" }))
    expect(await screen.findByRole("alert")).toHaveTextContent("cannot tell whether this was saved")

    // The person edits the text and presses the ordinary button instead of Retry.
    fireEvent.change(screen.getByLabelText(/What happened/), { target: { value: "Edited entry" } })
    fireEvent.click(screen.getByRole("button", { name: "Record entry" }))
    await waitFor(() => expect(server.callsTo("POST", `${S}/log`)).toHaveLength(2))
    const [first, second] = server.callsTo("POST", `${S}/log`)
    expect(second!.body).toEqual(first!.body)
    expect(second!.body).toMatchObject({ entry: "Original entry" })
    expect(second!.headers["Idempotency-Key"]).toBe(first!.headers["Idempotency-Key"])
    // Confirmation of the original did not erase the later edit, and the person is told.
    expect(await screen.findByText(/Your earlier entry was recorded/)).toBeInTheDocument()
    expect(screen.getByLabelText(/What happened/)).toHaveValue("Edited entry")
    const log = await screen.findByRole("list", { name: "Session log" })
    expect(within(log).getAllByRole("listitem")).toHaveLength(1)

    // Only a deliberate second press records the edited text, under its own key.
    fireEvent.click(screen.getByRole("button", { name: "Record entry" }))
    await waitFor(() => expect(server.callsTo("POST", `${S}/log`)).toHaveLength(3))
    expect(server.callsTo("POST", `${S}/log`)[2]!.body).toMatchObject({ entry: "Edited entry" })
    expect(server.callsTo("POST", `${S}/log`)[2]!.headers["Idempotency-Key"]).not.toBe(first!.headers["Idempotency-Key"])
  })

  it("does not show one session beneath another after a history jump and a failed read", async () => {
    server.on("GET", S, { body: session({ title: "Session One" }) })
    server.on("GET", "/campaigns/mundivita/sessions/s2", { status: 500, body: {} })
    const { router } = openApp(RUN)
    expect(await screen.findByRole("heading", { level: 1, name: "Run: Session One" })).toBeInTheDocument()
    await act(async () => {
      await router.navigate("/app/mundivita/sessions/s2/run")
    })
    expect(await screen.findByRole("alert")).toHaveTextContent("The session could not be loaded.")
    expect(screen.queryByText(/Session One/)).toBeNull()
    expect(screen.queryByRole("button", { name: "Add participant" })).toBeNull()
  })

  it("drops the session when a later read says access is gone", async () => {
    let status = 200
    server.on("GET", S, () => (status === 200 ? { body: session() } : { status, body: {} }))
    server.on("POST", `${S}/participants`, { status: 409, body: { error: { code: "session_participant_exists", message: "m", correlation_id: "c" } } })
    openApp(`${RUN}?section=participants`)
    await screen.findByRole("heading", { level: 1, name: "Run: The Hollow Road" })
    // The next read (after a refused add reloads the roster) is denied.
    status = 403
    fireEvent.focus(screen.getByRole("combobox", { name: "Character" }))
    fireEvent.click(await screen.findByRole("option", { name: /Cael/ }))
    fireEvent.click(screen.getByRole("button", { name: "Add participant" }))
    expect(await screen.findByText(/You do not have access to the session/)).toBeInTheDocument()
    expect(screen.queryByText(/The Hollow Road/)).toBeNull()
    expect(screen.queryByRole("button", { name: "Add participant" })).toBeNull()
  })
})

describe("shared roster on the run page", () => {
  const BORIN = { ...MIRA, session_participant_id: "p5", character_id: "c5", character_name: "Borin", character_kind: "npc" }

  it("offers Remove on the Prepare roster of a running session, and not on the review roster", async () => {
    server.on("GET", S, { body: playing({ participants: [MIRA] }) })
    openApp(`${RUN}?section=participants`)
    expect(await screen.findByRole("button", { name: "Remove Mira" })).toBeEnabled()
    expect(await rosterRow("Mira")).toHaveTextContent("Mira (NPC; role: NPC). Present.")
  })

  it("shows the same roster, read-only, in the wrap-up review of a running session", async () => {
    server.on("GET", S, { body: playing({ participants: [MIRA] }) })
    openApp(`${RUN}?section=review`)
    const review = await screen.findByRole("region", { name: "Session review" })
    expect(within(review).getByRole("link", { name: "Mira" }).closest("li")).toHaveTextContent(
      "Mira (NPC; role: NPC). Present.",
    )
    expect(within(review).queryByRole("button", { name: /Remove/ })).toBeNull()
  })

  it("keeps the roster controls held while the roster read has failed, and never repeats a confirmed remove", async () => {
    let failRead = false
    let state = playing({ participants: [MIRA, BORIN] })
    server.on("GET", S, () => (failRead ? { status: 500, body: {} } : { body: state }))
    server.on("POST", `${S}/participants/p1/remove`, () => {
      state = playing({ row_version: 4, participants: [{ ...MIRA, removed_at: "2026-10-12T20:00:00Z" }, BORIN] })
      failRead = true
      return { body: { session_id: "s1", row_version: 4, changed: true, session_participant_id: "p1" } }
    })
    openApp(`${RUN}?section=participants`)
    fireEvent.click(await screen.findByRole("button", { name: "Remove Mira" }))
    expect(await screen.findByText(/The latest session data could not be loaded/)).toBeInTheDocument()
    // The stale roster still lists Mira as present, but no control may act on it.
    expect(screen.getByRole("button", { name: "Remove Mira" })).toBeDisabled()
    expect(screen.getByRole("button", { name: "Remove Borin" })).toBeDisabled()
    expect(server.callsTo("POST", `${S}/participants/p1/remove`)).toHaveLength(1)

    failRead = false
    fireEvent.click(screen.getByRole("button", { name: "Try again" }))
    await waitFor(() => expect(screen.queryByRole("button", { name: "Remove Mira" })).toBeNull())
    expect(screen.getByRole("button", { name: "Remove Borin" })).toBeEnabled()
    expect(await rosterRow("Mira")).toHaveTextContent("Mira (NPC; role: NPC). Left.")
    expect(server.callsTo("POST", `${S}/participants/p1/remove`)).toHaveLength(1)
  })

  it("keeps a confirmed remove unrefreshed when its read is superseded, then resumes writes once the new version lands", async () => {
    const removed = playing({ row_version: 4, participants: [{ ...MIRA, removed_at: "2026-10-12T20:00:00Z" }, BORIN] })
    const resolvers: Array<(value: { body: unknown }) => void> = []
    let reads = 0
    server.on("GET", S, () => {
      reads += 1
      // The first read loads the page; every later read is held until the test releases it.
      return reads === 1
        ? { body: playing({ participants: [MIRA, BORIN] }) }
        : new Promise((resolve) => resolvers.push(resolve))
    })
    server.on("POST", `${S}/participants/p1/remove`, {
      body: { session_id: "s1", row_version: 4, changed: true, session_participant_id: "p1" },
    })
    server.on("POST", `${S}/participants`, {
      status: 409,
      body: { error: { code: "session_participant_exists", message: "m", correlation_id: "c" } },
    })
    openApp(`${RUN}?section=participants`)
    fireEvent.click(await screen.findByRole("button", { name: "Remove Mira" }))
    // The remove's own read (the second GET) is now in flight.
    await waitFor(() => expect(resolvers).toHaveLength(1))
    // A refused duplicate add starts another read, which supersedes the remove's.
    fireEvent.focus(screen.getByRole("combobox", { name: "Character" }))
    fireEvent.click(await screen.findByRole("option", { name: /Cael/ }))
    fireEvent.click(screen.getByRole("button", { name: "Add participant" }))
    await waitFor(() => expect(resolvers).toHaveLength(2))
    // The superseded read answers late with the old roster: it must change nothing.
    resolvers[0]!({ body: playing({ participants: [MIRA, BORIN] }) })

    // Removed but not yet shown: told so, nothing announced, and no participant write can be sent.
    expect(await screen.findByText(/Participant removed\. The latest participant list could not be loaded/)).toBeInTheDocument()
    expect(screen.getByTestId("authoring-announcer")).not.toHaveTextContent("Participant removed")
    expect(screen.getByRole("button", { name: "Remove Mira" })).toBeDisabled()
    const borin = screen.getByRole("button", { name: "Remove Borin" })
    expect(borin).toBeDisabled()
    expect(screen.getByRole("button", { name: "Add participant" })).toBeDisabled()
    fireEvent.click(borin)
    fireEvent.click(screen.getByRole("button", { name: "Add participant" }))
    expect(server.callsTo("POST", `${S}/participants/p1/remove`)).toHaveLength(1)
    expect(server.callsTo("POST", `${S}/participants/p5/remove`)).toHaveLength(0)
    expect(server.callsTo("POST", `${S}/participants`)).toHaveLength(1)

    // The authoritative version arrives: the removal shows and writes resume.
    resolvers[1]!({ body: removed })
    await waitFor(() => expect(screen.queryByRole("button", { name: "Remove Mira" })).toBeNull())
    expect(await rosterRow("Mira")).toHaveTextContent("Mira (NPC; role: NPC). Left.")
    expect(screen.queryByText(/The latest participant list could not be loaded/)).toBeNull()
    expect(screen.getByRole("button", { name: "Remove Borin" })).toBeEnabled()
    expect(screen.getByRole("button", { name: "Add participant" })).toBeEnabled()
    expect(server.callsTo("POST", `${S}/participants/p1/remove`)).toHaveLength(1)
  })

  it("never shows one session's roster on another session after navigation", async () => {
    server.on("GET", S, { body: playing({ participants: [MIRA] }) })
    server.on("GET", "/campaigns/mundivita/sessions/s2", { status: 500, body: {} })
    const { router } = openApp(`${RUN}?section=participants`)
    await rosterRow("Mira")
    await act(async () => {
      await router.navigate("/app/mundivita/sessions/s2/run?section=participants")
    })
    expect(await screen.findByRole("alert")).toHaveTextContent("The session could not be loaded.")
    expect(screen.queryByRole("link", { name: "Mira", hidden: true })).toBeNull()
    expect(screen.queryByRole("button", { name: /Remove/ })).toBeNull()
  })
})

describe("session run page: recording a time in the picker", () => {
    // Record a narrative time ("after Year 1") through the picker's dialog.
    async function recordThroughDialog() {
        fireEvent.click(await screen.findByRole("button", { name: "Record a new time" }))
        const dialog = await screen.findByRole("dialog", { name: "Record a world time" })
        fireEvent.change(within(dialog).getByRole("textbox", { name: /Describe this moment/ }), { target: { value: "Dawn" } })
        fireEvent.change(within(dialog).getByRole("combobox", { name: /Comes after/ }), { target: { value: "t1" } })
        fireEvent.click(within(dialog).getByRole("button", { name: "Record time" }))
        await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull())
    }

    it("chooses the recorded start time and does not start the session", async () => {
        let recorded = false
        server.on("GET", S, { body: session() })
        server.on("GET", /\/campaigns\/mundivita\/world-times/, () => ({
            body: { items: recorded ? [TIME("t9", "Dawn"), TIME("t1", "Year 1")] : [TIME("t1", "Year 1")], next_cursor: null },
        }))
        server.on("POST", /\/campaigns\/mundivita\/world-times/, () => {
            recorded = true
            return { status: 201, body: { world_time_id: "t9", created: true, changed: true } }
        })
        openApp(`${RUN}?section=log`)
        await screen.findByRole("button", { name: "Start session" })
        await recordThroughDialog()
        await waitFor(() => expect(screen.getByRole("combobox", { name: /Starts at/ })).toHaveValue("t9"))
        expect(server.callsTo("POST", `${S}/start`)).toHaveLength(0)
    })
})
