import { fireEvent, screen, waitFor, within } from "@testing-library/react"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"
import { installCampaignShellMocks, openApp } from "./test/campaignRoutes"
import type { MockServer } from "./test/authoringHarness"

vi.mock("./hooks/useSessionBootstrap", () => ({ useSessionBootstrap: vi.fn() }))
vi.mock("./api/userPreferences", () => ({
  recordLastVisitedCampaign: vi.fn(() => Promise.resolve()),
}))

const E = "/campaigns/mundivita/events/e1"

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

const view = (extra: Record<string, unknown> = {}) => ({
  event_id: "e1",
  name: "Mira is hurt",
  event_type_code: "hit_points_adjusted",
  status: "recorded",
  world_time_id: "t1",
  world_time: "Year 1",
  session_id: null,
  details: "Fell from the wall",
  participants: [{ entity_id: "c1", name: "Mira", role: "actor" }],
  effects: [
    { component: "current_hit_points", target_entity_id: "c1", previous: 20, new: 13, application_status: "applied" },
  ],
  correction: null,
  corrects_event_id: null,
  ...extra,
})

const preview = (extra: Record<string, unknown> = {}) => ({
  event_id: "e1",
  status: "recorded",
  can_correct: true,
  is_correction: false,
  effects: [{ component: "current_hit_points", target_entity_id: "c1", reversible: true, reason: null }],
  ...extra,
})

let server: MockServer

beforeEach(() => {
  server = installCampaignShellMocks()
  server.on("GET", /\/campaigns\/mundivita\/world-times/, {
    body: { items: [TIME("t2", "Year 2"), TIME("t1", "Year 1")], next_cursor: null },
  })
  server.on("GET", "/campaigns/mundivita/calendars", { body: { calendars: [] } })
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe("event pages", () => {
  it("shows an event with what it changed and whether that can be reversed", async () => {
    server.on("GET", E, { body: view() })
    server.on("GET", `${E}/correction-preview`, { body: preview() })
    openApp("/app/mundivita/events/e1")
    expect(await screen.findByRole("heading", { level: 1, name: "Mira is hurt" })).toBeInTheDocument()
    expect(screen.getAllByRole("main")).toHaveLength(1)
    expect(await screen.findByText(/Hit points: 20 to 13 \(can be reversed\)/)).toBeInTheDocument()
    expect(screen.getByText(/GM notes: Fell from the wall/)).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Void event" })).toBeEnabled()
  })

  it("explains a build change with the shared explanation, both times and the correction link", async () => {
    server.on("GET", E, {
      body: view({
        name: "A character build was activated",
        event_type_code: "character_build_activated",
        effects: [],
        explanation: {
          event_id: "e1",
          family: "character_build_activated",
          in_world_time: "Year 1",
          recorded_at: "2026-10-25T03:04:05+00:00",
          subject: { state: "named", kind: "character", entity_id: "c1", name: "Mira", openable: true },
          party: null,
          build_detail: "full",
          previous_build: { state: "named", kind: "build", entity_id: null, name: "Fighter 1", openable: false },
          new_build: { state: "named", kind: "build", entity_id: null, name: "Fighter 2", openable: false },
          previous_time: null,
          new_time: null,
          travel: null,
          session: null,
          relations: [
            {
              relation: "corrected_by",
              event: { state: "named", kind: "event", entity_id: "e9", name: "A recorded event was corrected", openable: true },
              reason: "Wrong build",
            },
          ],
        },
      }),
    })
    server.on("GET", `${E}/correction-preview`, { body: preview({ effects: [] }) })
    openApp("/app/mundivita/events/e1")
    expect(await screen.findByText("Mira's active build changed from Fighter 1 to Fighter 2.")).toBeInTheDocument()
    expect(screen.getByText("In-world time")).toBeInTheDocument()
    expect(screen.getByText("Recorded", { selector: "dt" })).toBeInTheDocument()
    expect(screen.getByRole("link", { name: "A recorded event was corrected" })).toHaveAttribute(
      "href",
      "/app/mundivita/events/e9",
    )
    expect(screen.getByText(/Reason: Wrong build/)).toBeInTheDocument()
  })

  it("names a travel event's places and links its session, never printing an id", async () => {
    server.on("GET", E, {
      body: view({
        name: "Characters traveled",
        event_type_code: "characters_traveled",
        session_id: "s1",
        details: null,
        effects: [
          {
            component: "current_location_id",
            target_entity_id: "c1",
            previous: null,
            new: "5f0d1c92-0000-4000-8000-000000000001",
            application_status: "applied",
            target_name: "Aldric",
            previous_name: null,
            new_name: "Southmark",
          },
          {
            component: "current_location_id",
            target_entity_id: "c2",
            previous: "5f0d1c92-0000-4000-8000-000000000002",
            new: "5f0d1c92-0000-4000-8000-000000000003",
            application_status: "applied",
            target_name: "Mira",
            previous_name: "Northmark",
            new_name: null,
          },
        ],
      }),
    })
    server.on("GET", `${E}/correction-preview`, { body: preview() })
    openApp("/app/mundivita/events/e1")
    expect(await screen.findByText(/Location: Aldric: No earlier location recorded to Southmark/)).toBeInTheDocument()
    expect(screen.getByText(/Location: Mira: Northmark to Unavailable place/)).toBeInTheDocument()
    expect(screen.queryByText(/5f0d1c92/)).toBeNull()
    expect(screen.getByRole("link", { name: "its session" })).toHaveAttribute("href", "/app/mundivita/sessions/s1")
  })

  it("names the time, party, build and condition an effect points at, never printing an id", async () => {
    const effect = (component: string, previous: string | null, next: string | null, previousName: string | null, newName: string | null) => ({
      component,
      target_entity_id: "c1",
      previous,
      new: next,
      application_status: "applied",
      target_name: null,
      previous_name: previousName,
      new_name: newName,
    })
    server.on("GET", E, {
      body: view({
        effects: [
          effect("current_world_time_id", null, "7a000000-0000-4000-8000-000000000001", null, "Year 1, Firstfall 1"),
          effect("party_membership", "7a000000-0000-4000-8000-000000000002", null, "The Lanterns", null),
          effect("character_build_id", "7a000000-0000-4000-8000-000000000003", "7a000000-0000-4000-8000-000000000004", "Fighter 1", null),
          effect("organization_status_id", null, "dormant", null, null),
          effect("condition_id", null, "7a000000-0000-4000-8000-000000000005", null, "Poisoned"),
        ],
      }),
    })
    server.on("GET", `${E}/correction-preview`, { body: preview() })
    openApp("/app/mundivita/events/e1")
    expect(await screen.findByText(/Campaign time: none to Year 1, Firstfall 1/)).toBeInTheDocument()
    expect(screen.getByText(/Party membership: The Lanterns to none/)).toBeInTheDocument()
    expect(screen.getByText(/Active build: Fighter 1 to an unavailable record/)).toBeInTheDocument()
    expect(screen.getByText(/Operational status: none to dormant/)).toBeInTheDocument()
    expect(screen.getByText(/Condition: none to Poisoned/)).toBeInTheDocument()
    expect(screen.queryByText(/7a000000/)).toBeNull()
  })

  it("shows the words for an object effect and never its ids", async () => {
    const effect = (component: string, previousName: string | null, newName: string | null) => ({
      component,
      target_entity_id: "c1",
      previous: { owner_entity_id: "7a000000-0000-4000-8000-000000000001" },
      new: { owner_entity_id: "7a000000-0000-4000-8000-000000000002" },
      application_status: "applied",
      target_name: null,
      previous_name: previousName,
      new_name: newName,
    })
    server.on("GET", E, {
      body: view({ effects: [effect("item_ownership", "Aldric", "no owner"), effect("some_later_component", null, null)] }),
    })
    server.on("GET", `${E}/correction-preview`, { body: preview() })
    openApp("/app/mundivita/events/e1")
    expect(await screen.findByText(/Owner: Aldric to no owner/)).toBeInTheDocument()
    expect(screen.getByText(/some later component: details not shown to details not shown/)).toBeInTheDocument()
    expect(screen.queryByText(/7a000000/)).toBeNull()
  })

  it("explains why an event cannot be corrected and disables the actions", async () => {
    server.on("GET", E, { body: view() })
    server.on("GET", `${E}/correction-preview`, {
      body: preview({
        can_correct: false,
        effects: [{ component: "current_hit_points", target_entity_id: "c1", reversible: false, reason: "state_changed" }],
      }),
    })
    openApp("/app/mundivita/events/e1")
    expect(await screen.findByText(/cannot be corrected automatically: what it changed has changed since/)).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Void event" })).toBeDisabled()
    expect(screen.getByRole("button", { name: "Correct event" })).toBeDisabled()
  })

  it("voids after a confirmation that requires a reason", async () => {
    let state = view()
    server.on("GET", E, () => ({ body: state }))
    server.on("GET", `${E}/correction-preview`, () => ({ body: preview({ status: state.status }) }))
    server.on("POST", `${E}/void`, () => {
      state = view({
        status: "voided",
        correction: { kind: "void", reason: "Entered twice", correcting_event_id: "e2", replacement_event_id: null },
      })
      return { body: { event_id: "e1", status: "voided", correction_id: "k1", correcting_event_id: "e2" } }
    })
    openApp("/app/mundivita/events/e1")
    fireEvent.click(await screen.findByRole("button", { name: "Void event" }))
    const dialog = await screen.findByRole("dialog", { name: "Void this event?" })
    fireEvent.click(within(dialog).getByRole("button", { name: "Void event" }))
    expect(await within(dialog).findByText("Enter a reason.")).toBeInTheDocument()
    expect(server.callsTo("POST", /./)).toHaveLength(0)
    fireEvent.change(within(dialog).getByLabelText(/Reason/), { target: { value: "Entered twice" } })
    fireEvent.click(within(dialog).getByRole("button", { name: "Void event" }))
    await waitFor(() => expect(server.callsTo("POST", `${E}/void`)).toHaveLength(1))
    const [call] = server.callsTo("POST", `${E}/void`)
    expect(call!.body).toEqual({ reason: "Entered twice" })
    expect(call!.headers["Idempotency-Key"]).toBeTruthy()
    expect(await screen.findByText(/This event was voided: Entered twice/)).toBeInTheDocument()
  })

  it("reports a confirmed void when the event re-read fails, holds the actions, and recovers by reading both again", async () => {
    const fails = { event: true, preview: false }
    let state = view()
    let failing = { event: false, preview: false }
    server.on("GET", E, () => (failing.event ? { status: 500, body: {} } : { body: state }))
    server.on("GET", `${E}/correction-preview`, () =>
      failing.preview ? { status: 500, body: {} } : { body: preview({ status: state.status }) },
    )
    server.on("POST", `${E}/void`, () => {
      state = view({
        status: "voided",
        correction: { kind: "void", reason: "Entered twice", correcting_event_id: "e2", replacement_event_id: null },
      })
      failing = fails
      return { body: { event_id: "e1", status: "voided", correction_id: "k1", correcting_event_id: "e2" } }
    })
    openApp("/app/mundivita/events/e1")
    fireEvent.click(await screen.findByRole("button", { name: "Void event" }))
    const dialog = await screen.findByRole("dialog", { name: "Void this event?" })
    fireEvent.change(within(dialog).getByLabelText(/Reason/), { target: { value: "Entered twice" } })
    fireEvent.click(within(dialog).getByRole("button", { name: "Void event" }))

    expect(await screen.findByText(/Event voided\. The latest event could not be loaded/)).toBeInTheDocument()
    const live = screen.getByTestId("authoring-announcer")
    expect(live).toHaveTextContent("Saved, but the latest data could not be loaded.")
    expect(live).not.toHaveTextContent(/^Event voided/)
    // The page stays on what it last read, and cannot void or correct that event a second time.
    expect(screen.getByRole("heading", { level: 1, name: "Mira is hurt" })).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Void event" })).toBeDisabled()
    expect(screen.getByRole("button", { name: "Correct event" })).toBeDisabled()

    failing = { event: false, preview: false }
    fireEvent.click(screen.getByRole("button", { name: "Try again" }))
    expect(await screen.findByText(/This event was voided: Entered twice/)).toBeInTheDocument()
    await waitFor(() => expect(live).toHaveTextContent("Event voided"))
    expect(screen.queryByText(/could not be loaded/)).toBeNull()
    expect(server.callsTo("POST", `${E}/void`)).toHaveLength(1)
  })

  it("reports a confirmed void when only the correction preview re-read fails: the void shows, the page says it is behind, and no completion is announced until both reads work", async () => {
    let state = view()
    let previewFails = false
    server.on("GET", E, () => ({ body: state }))
    server.on("GET", `${E}/correction-preview`, () =>
      previewFails ? { status: 500, body: {} } : { body: preview({ status: state.status }) },
    )
    server.on("POST", `${E}/void`, () => {
      state = view({
        status: "voided",
        correction: { kind: "void", reason: "Entered twice", correcting_event_id: "e2", replacement_event_id: null },
      })
      previewFails = true
      return { body: { event_id: "e1", status: "voided", correction_id: "k1", correcting_event_id: "e2" } }
    })
    openApp("/app/mundivita/events/e1")
    fireEvent.click(await screen.findByRole("button", { name: "Void event" }))
    const dialog = await screen.findByRole("dialog", { name: "Void this event?" })
    fireEvent.change(within(dialog).getByLabelText(/Reason/), { target: { value: "Entered twice" } })
    fireEvent.click(within(dialog).getByRole("button", { name: "Void event" }))

    // The event read worked and shows the void; the form that sent it is gone with it. The page still
    // says what it shows may be behind, and "Event voided" is not announced as done yet.
    expect(await screen.findByText(/This event was voided: Entered twice/)).toBeInTheDocument()
    expect(await screen.findByText(/The latest event could not be loaded/)).toBeInTheDocument()
    expect(screen.getByTestId("authoring-announcer")).not.toHaveTextContent("Event voided")

    previewFails = false
    fireEvent.click(screen.getByRole("button", { name: "Try again" }))
    await waitFor(() => expect(screen.queryByText(/could not be loaded/)).toBeNull())
    await waitFor(() => expect(screen.getByTestId("authoring-announcer")).toHaveTextContent("Event voided"))
    expect(server.callsTo("POST", `${E}/void`)).toHaveLength(1)
  })

  it("corrects with a replacement and shows a refusal inside the dialog", async () => {
    server.on("GET", E, { body: view({ event_type_code: "other", effects: [] }) })
    server.on("GET", `${E}/correction-preview`, { body: preview({ effects: [] }) })
    server.on("POST", `${E}/correct`, {
      status: 409,
      body: { error: { code: "correction_not_reversible", message: "m", correlation_id: "c" } },
    })
    openApp("/app/mundivita/events/e1")
    fireEvent.click(await screen.findByRole("button", { name: "Correct event" }))
    const dialog = await screen.findByRole("dialog", { name: "Correct this event?" })
    fireEvent.change(within(dialog).getByLabelText(/Reason/), { target: { value: "Wrong person" } })
    fireEvent.change(within(dialog).getByLabelText(/What really happened/), {
      target: { value: "Bryn is hurt" },
    })
    fireEvent.click(within(dialog).getByRole("button", { name: "Correct event" }))
    await waitFor(() => expect(server.callsTo("POST", `${E}/correct`)).toHaveLength(1))
    expect(server.callsTo("POST", `${E}/correct`)[0]!.body).toEqual({
      reason: "Wrong person",
      replacement: { event_type_code: "other", name: "Bryn is hurt", details: "Fell from the wall", world_time_id: null },
    })
    expect(await within(dialog).findByRole("alert")).toHaveTextContent("cannot be corrected automatically")
  })

  it("shows a correction as such with links, and offers no actions", async () => {
    server.on("GET", E, {
      body: view({
        status: "corrected",
        correction: { kind: "correct", reason: "Wrong person", correcting_event_id: "e2", replacement_event_id: "e3" },
      }),
    })
    server.on("GET", `${E}/correction-preview`, { body: preview({ status: "corrected", can_correct: false }) })
    openApp("/app/mundivita/events/e1")
    expect(await screen.findByText(/This event was corrected: Wrong person/)).toBeInTheDocument()
    expect(screen.getByRole("link", { name: "The replacement" })).toHaveAttribute(
      "href",
      "/app/mundivita/events/e3",
    )
    expect(screen.queryByRole("button", { name: "Void event" })).toBeNull()
  })

  it("records an event after validating, with an idempotency key", async () => {
    server.on("POST", "/campaigns/mundivita/events", {
      status: 201,
      body: { event_id: "e9" },
    })
    server.on("GET", "/campaigns/mundivita/events/e9", { body: view({ event_id: "e9", name: "The door opens", effects: [], event_type_code: "other" }) })
    server.on("GET", "/campaigns/mundivita/events/e9/correction-preview", { body: preview({ event_id: "e9", effects: [] }) })
    openApp("/app/mundivita/events/new")
    expect(await screen.findByRole("heading", { level: 1, name: "Record an event" })).toBeInTheDocument()
    fireEvent.click(await screen.findByRole("button", { name: "Record event" }))
    expect((await screen.findAllByText("Enter what happened.")).length).toBeGreaterThan(0)
    expect(server.callsTo("POST", /./)).toHaveLength(0)
    fireEvent.change(screen.getByLabelText(/What happened/), { target: { value: "The door opens" } })
    fireEvent.change(await screen.findByRole("combobox", { name: /When/ }), { target: { value: "t1" } })
    fireEvent.click(screen.getByRole("button", { name: "Record event" }))
    await waitFor(() => expect(server.callsTo("POST", "/campaigns/mundivita/events")).toHaveLength(1))
    expect(server.callsTo("POST", "/campaigns/mundivita/events")[0]!.body).toEqual({
      world_time_id: "t1",
      event_type_code: "other",
      name: "The door opens",
      details: null,
    })
    expect(await screen.findByRole("heading", { level: 1, name: "The door opens" })).toBeInTheDocument()
  })

  it("denies the pages to a member who cannot edit canon", async () => {
    openApp("/app/mundivita/events/e1", ["campaign.view"])
    expect(await screen.findByRole("alert")).toHaveTextContent("do not have permission")
  })
})

describe("event pages: recording a time in the picker", () => {
    // Record a narrative time ("after Year 1") through the picker's dialog.
    async function recordThroughDialog() {
        fireEvent.click(await screen.findByRole("button", { name: "Record a new time" }))
        const dialog = await screen.findByRole("dialog", { name: "Record a world time" })
        fireEvent.change(within(dialog).getByRole("textbox", { name: /Describe this moment/ }), { target: { value: "Dawn" } })
        fireEvent.change(within(dialog).getByRole("combobox", { name: /Comes after/ }), { target: { value: "t1" } })
        fireEvent.click(within(dialog).getByRole("button", { name: "Record time" }))
        await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull())
    }

    it("keeps what was typed, chooses the recorded time, and records no event", async () => {
        let recorded = false
        server.on("GET", /\/campaigns\/mundivita\/world-times/, () => ({
            body: { items: recorded ? [TIME("t9", "Dawn"), TIME("t1", "Year 1")] : [TIME("t1", "Year 1")], next_cursor: null },
        }))
        server.on("POST", /\/campaigns\/mundivita\/world-times/, () => {
            recorded = true
            return { status: 201, body: { world_time_id: "t9", created: true, changed: true } }
        })
        openApp("/app/mundivita/events/new")
        fireEvent.change(await screen.findByLabelText(/What happened/), { target: { value: "The door opens" } })
        await recordThroughDialog()
        await waitFor(() => expect(screen.getByRole("combobox", { name: /When/ })).toHaveValue("t9"))
        expect(screen.getByLabelText(/What happened/)).toHaveValue("The door opens")
        expect(server.callsTo("POST", "/campaigns/mundivita/events")).toHaveLength(0)
    })
})

// P15-C22-S02-T28 (F-C22-037): an event a branch campaign inherits from an ancestor timeline is readable here
// and read-only. The page offers no Void or Correct, ignores the correction check it asked for on arrival (the
// server refuses it) and never asks again, and says why without naming the campaign that recorded it.
describe("an inherited event", () => {
    const NOTE = "Recorded before this timeline branched. It can be corrected only where it was recorded."

    it("I1 is shown read-only, without asking what correcting it would change", async () => {
        server.on("GET", E, { body: view({ inherited: true, effects: [] }) })
        server.on("GET", `${E}/correction-preview`, { status: 404, body: { error: { code: "not_found", message: "m", correlation_id: "c" } } })
        openApp("/app/mundivita/events/e1")
        expect(await screen.findByRole("heading", { level: 1, name: "Mira is hurt" })).toBeInTheDocument()
        expect(await screen.findByText(NOTE)).toBeInTheDocument()
        expect(screen.queryByRole("button", { name: "Void event" })).toBeNull()
        expect(screen.queryByRole("button", { name: /Correct/ })).toBeNull()
        expect(screen.queryByText(/correction options/)).toBeNull()
        // Asked beside the event on arrival, as for any event, and never again once the event says it is inherited.
        expect(server.callsTo("GET", `${E}/correction-preview`).length).toBeLessThanOrEqual(1)
    })

    it("I2 still shows a correction the recording campaign made, as links only", async () => {
        server.on("GET", E, {
            body: view({
                inherited: true,
                status: "corrected",
                effects: [],
                correction: { kind: "correct", reason: "Wrong detail", correcting_event_id: "e9", replacement_event_id: null },
            }),
        })
        openApp("/app/mundivita/events/e1")
        expect(await screen.findByRole("link", { name: "The correcting event" })).toBeInTheDocument()
        expect(screen.getByText(NOTE)).toBeInTheDocument()
        expect(screen.queryByRole("link", { name: "The replacement" })).toBeNull()
        expect(screen.queryByText(/correction options/)).toBeNull()
    })

    it("I3 an event recorded here still reads its correction check and offers Void", async () => {
        server.on("GET", E, { body: view({ inherited: false }) })
        server.on("GET", `${E}/correction-preview`, { body: preview() })
        openApp("/app/mundivita/events/e1")
        expect(await screen.findByRole("button", { name: "Void event" })).toBeEnabled()
        expect(screen.queryByText(NOTE)).toBeNull()
        expect(server.callsTo("GET", `${E}/correction-preview`)).toHaveLength(1)
    })
})
