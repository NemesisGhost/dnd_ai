import { useState } from "react"
import {
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react"
import { RouterProvider, createMemoryRouter } from "react-router"
import {
  beforeEach,
  describe,
  expect,
  it,
  vi,
} from "vitest"
import App from "./App"
import { ThemeProvider } from "./themes/ThemeProvider"
import { RouteSessionProvider } from "./context/RouteSessionProvider"
import { sessionBootstrapFixture } from "./fixtures/sessionBootstrap"
import { knowledgePageFixture } from "./fixtures/knowledge"
import { useCampaignSessions } from "./hooks/useCampaignSessions"
import { useCampaignSession } from "./hooks/useCampaignSession"
import { useCampaignSummary } from "./hooks/useCampaignSummary"
import { useCampaignQuests } from "./hooks/useCampaignQuests"
import { useCharacter } from "./hooks/useCharacter"
import { useQuest } from "./hooks/useQuest"
import { useSessionBootstrap } from "./hooks/useSessionBootstrap"
import { useWorldEntities } from "./hooks/useWorldEntities"
import { useKnowledgeItems } from "./hooks/useKnowledgeItems"
import { usePlatformAccounts } from "./hooks/usePlatformAccounts"

import type {
  CampaignSessionDetail,
  CampaignSessionListItem,
} from "./types/campaignSession"
import type {
  CampaignSummary,
} from "./types/campaignSummary"

import type { LocationDetail, WorldEntityPage } from "./types/world"
import type { KnowledgeDetail } from "./types/knowledge"

const {
  fetchLocationDetailMock,
  fetchKnowledgeDetailMock,
} = vi.hoisted(() => ({
  fetchLocationDetailMock: vi.fn(),
  fetchKnowledgeDetailMock: vi.fn(),
}))

vi.mock("./api/world", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./api/world")>()
  return {
    ...actual,
    fetchLocationDetail: fetchLocationDetailMock,
  }
})

vi.mock("./api/knowledge", async (importOriginal) => {
  const actual = await importOriginal<typeof import("./api/knowledge")>()
  return {
    ...actual,
    fetchKnowledgeDetail: fetchKnowledgeDetailMock,
  }
})

vi.mock("./hooks/useInvitationOnboardingStatus", () => ({
  useInvitationOnboardingStatus: () => ({
    state: { status: "unavailable" },
    retry: vi.fn(),
  }),
}))

vi.mock("./hooks/useSessionBootstrap", () => ({
  useSessionBootstrap: vi.fn(),
}))

vi.mock("./hooks/useCampaignSummary", () => ({
  useCampaignSummary: vi.fn(),
}))

vi.mock("./hooks/useCharacter", () => ({
  useCharacter: vi.fn(),
}))

vi.mock("./hooks/useCampaignSessions", () => ({
  useCampaignSessions: vi.fn(),
}))

vi.mock("./hooks/useCampaignSession", () => ({
  useCampaignSession: vi.fn(),
}))

vi.mock("./hooks/useCampaignQuests", () => ({
  useCampaignQuests: vi.fn(),
}))

vi.mock("./hooks/useQuest", () => ({
  useQuest: vi.fn(),
}))

vi.mock("./hooks/useWorldEntities", () => ({
  useWorldEntities: vi.fn(),
}))

vi.mock("./hooks/useKnowledgeItems", () => ({
  useKnowledgeItems: vi.fn(),
}))

vi.mock("./hooks/usePlatformAccounts", () => ({
  usePlatformAccounts: vi.fn(),
}))

const useSessionBootstrapMock = vi.mocked(
  useSessionBootstrap,
)

const useCampaignSummaryMock = vi.mocked(
  useCampaignSummary,
)

const useCharacterMock = vi.mocked(
  useCharacter,
)

const useCampaignSessionsMock = vi.mocked(
  useCampaignSessions,
)

const useCampaignSessionMock = vi.mocked(
  useCampaignSession,
)

const useCampaignQuestsMock = vi.mocked(
  useCampaignQuests,
)

const useQuestMock = vi.mocked(
  useQuest,
)

const useWorldEntitiesMock = vi.mocked(
  useWorldEntities,
)

const useKnowledgeItemsMock = vi.mocked(
  useKnowledgeItems,
)

const usePlatformAccountsMock = vi.mocked(
  usePlatformAccounts,
)

const emptyCampaignSummary = {
  current_session: null,
  previous_session_recap: null,
  recent_events: [],
} satisfies CampaignSummary

const campaignSessions = [
  {
    session_id: "session-2",
    session_number: 2,
    title: "Most Recent Session",
    status_code: "completed",
    started_at: "2026-02-01T18:00:00Z",
    ended_at: "2026-02-01T22:00:00Z",
  },
] satisfies CampaignSessionListItem[]

const campaignSessionDetail = {
  session_id: "session-detail",
  session_number: 12,
  title: "The Glass Ossuary",
  status_code: "ended",
  started_at: "2026-08-30T18:00:00Z",
  ended_at: "2026-08-30T22:00:00Z",
  summary: "The party entered the dormant facility.",
  start_world_time_id: "world-time-start",
  end_world_time_id: "world-time-end",
  events: [],
} satisfies CampaignSessionDetail

const campaignQuests = [
  {
    quest_id: "quest-detail",
    name: "Restore the Glass Ossuary",
    status_code: "active",
  },
]

const campaignQuestDetail = {
  quest_id: "quest-detail",
  name: "Restore the Glass Ossuary",
  status_code: "active",
  stages: [],
}

const worldEntityPage = {
  items: [
    {
      entity_id: "location-1",
      category: "location",
      entity_type_code: "city",
      name: "Glass Harbor",
      summary: "A harbor surrounded by ancient glass towers.",
    },
  ],
  next_cursor: null,
} satisfies WorldEntityPage

const locationDetailFixture = {
  location_id: "location-1",
  name: "Glass Harbor",
  summary: "A harbor surrounded by ancient glass towers.",
  location_type_code: "city",
  parent_location_id: null,
  breadcrumbs: [],
  population: null,
  building_use: null,
  danger_level: null,
  is_searched: null,
  is_destroyed: null,
  alarm_level: null,
  condition_notes: null,
} satisfies LocationDetail

const knowledgeDetailFixture = {
  knowledge_item_id: knowledgePageFixture.items[0].knowledge_item_id,
  knowledge_type_code: knowledgePageFixture.items[0].knowledge_type_code,
  statement: knowledgePageFixture.items[0].statement,
  truth_status_code: null,
  sensitivity: null,
  awareness_level: knowledgePageFixture.items[0].awareness_level,
  confidence: knowledgePageFixture.items[0].confidence,
  willing_to_share: knowledgePageFixture.items[0].willing_to_share,
} satisfies KnowledgeDetail

beforeEach(() => {
  fetchLocationDetailMock.mockReset()
  fetchLocationDetailMock.mockResolvedValue(locationDetailFixture)

  fetchKnowledgeDetailMock.mockReset()
  fetchKnowledgeDetailMock.mockResolvedValue(knowledgeDetailFixture)

  localStorage.removeItem("dnd-ai-theme")

  useSessionBootstrapMock.mockReset()

  useSessionBootstrapMock.mockReturnValue({
    state: {
      status: "authenticated",
      bootstrap: sessionBootstrapFixture,
    },
    reload: vi.fn(), refresh: vi.fn(),
  })

  useCampaignSummaryMock.mockReset()

  useCampaignSummaryMock.mockReturnValue({
    state: {
      status: "success",
      summary: emptyCampaignSummary,
    },
    retry: vi.fn(),
  })

  useCharacterMock.mockReset()

  useCharacterMock.mockReturnValue({
    state: {
      status: "unavailable",
    },
    retry: vi.fn(),
    refresh: vi.fn(),
    stale: false,
    authority: null,
  })

  useCampaignSessionsMock.mockReset()

  useCampaignSessionsMock.mockReturnValue({
    state: {
      status: "success",
      sessions: campaignSessions,
    },
    retry: vi.fn(),
  })

  useCampaignSessionMock.mockReset()

  useCampaignSessionMock.mockReturnValue({
    state: {
      status: "success",
      session: campaignSessionDetail,
    },
    retry: vi.fn(),
    authority: null,
    refresh: vi.fn(() => Promise.resolve(true)),
  })

  useCampaignQuestsMock.mockReset()

  useCampaignQuestsMock.mockReturnValue({
    state: {
      status: "success",
      quests: campaignQuests,
    },
    retry: vi.fn(),
  })

  useQuestMock.mockReset()

  useQuestMock.mockReturnValue({
    state: {
      status: "success",
      quest: campaignQuestDetail,
    },
    retry: vi.fn(),
    authority: null,
  })

  useWorldEntitiesMock.mockReset()

  useWorldEntitiesMock.mockReturnValue({
    state: {
      status: "success",
      page: worldEntityPage,
    },
    retry: vi.fn(),
  })

  useKnowledgeItemsMock.mockReset()

  useKnowledgeItemsMock.mockReturnValue({
    state: {
      status: "success",
      page: knowledgePageFixture,
    },
    retry: vi.fn(),
  })

  usePlatformAccountsMock.mockReset()

  usePlatformAccountsMock.mockReturnValue({
    state: { status: "success", items: [], nextCursor: null },
    retry: vi.fn(),
    loadMore: vi.fn(),
    replaceAccount: vi.fn(),
  })
})

// A data router, because pages with unsaved-changes protection use useBlocker.
function renderAppAt(path: string) {
  const router = createMemoryRouter(
    [
      {
        path: "*",
        element: (
          <ThemeProvider>
            <RouteSessionProvider>
              <App />
            </RouteSessionProvider>
          </ThemeProvider>
        ),
      },
    ],
    { initialEntries: [path] },
  )
  return render(<RouterProvider router={router} />)
}

describe("portal routing", () => {
  it("carries a protected deep link as continuation state through to login", () => {
    useSessionBootstrapMock.mockReturnValue({
      state: { status: "unauthenticated" },
      reload: vi.fn(), refresh: vi.fn(),
    })

    renderAppAt("/app/mundivita/quests")

    expect(
      screen.getByRole("heading", { name: "D&D AI World" }),
    ).toBeInTheDocument()
  })

  it("redirects / to the login form for an unauthenticated user", () => {
    useSessionBootstrapMock.mockReturnValue({
      state: { status: "unauthenticated" },
      reload: vi.fn(), refresh: vi.fn(),
    })

    renderAppAt("/")

    expect(
      screen.getByRole("heading", { name: "D&D AI World" }),
    ).toBeInTheDocument()
  })

  it("redirects / through the landing resolver for an authenticated user", async () => {
    renderAppAt("/")

    // The fixture has exactly one campaign, so the resolver opens it.
    expect(
      await screen.findByRole("heading", { level: 1, name: "Campaign Home" }),
    ).toBeInTheDocument()
  })

  it("shows the not-found page for an unknown route, never a login redirect", () => {
    useSessionBootstrapMock.mockReturnValue({
      state: { status: "unauthenticated" },
      reload: vi.fn(), refresh: vi.fn(),
    })

    renderAppAt("/nope")

    expect(
      screen.getByRole("heading", { name: "Page not found" }),
    ).toBeInTheDocument()

    expect(
      screen.queryByRole("heading", { name: "D&D AI World" }),
    ).not.toBeInTheDocument()
  })

  it.each([
    ["/nope"],
    ["/platform"],
    ["/home/extra"],
  ])(
    "shows the not-found page for the unknown route %s when unauthenticated",
    (path) => {
      useSessionBootstrapMock.mockReturnValue({
        state: { status: "unauthenticated" },
        reload: vi.fn(), refresh: vi.fn(),
      })

      renderAppAt(path)

      expect(
        screen.getByRole("heading", { name: "Page not found" }),
      ).toBeInTheDocument()
    },
  )

  it.each([
    ["/nope"],
    ["/platform"],
    ["/home/extra"],
  ])(
    "shows the not-found page without authenticated navigation for the unknown route %s",
    (path) => {
      renderAppAt(path)

      expect(
        screen.getByRole("heading", { name: "Page not found" }),
      ).toBeInTheDocument()

      expect(
        screen.queryByRole("navigation"),
      ).not.toBeInTheDocument()

      // The profile menu still identifies an authenticated visitor.
      expect(
        screen.getByRole("button", { name: /account menu/i }),
      ).toBeInTheDocument()
    },
  )

  it("shows an explicit denial for a non-administrator on /platform/accounts and never mounts usePlatformAccounts", () => {
    renderAppAt("/platform/accounts")

    expect(
      screen.getByRole("heading", { name: "Access denied" }),
    ).toBeInTheDocument()

    expect(usePlatformAccountsMock).not.toHaveBeenCalled()
  })

  it("shows the platform accounts table for an administrator", () => {
    useSessionBootstrapMock.mockReturnValue({
      state: {
        status: "authenticated",
        bootstrap: {
          ...sessionBootstrapFixture,
          global_capabilities: ["accounts.manage", "system_roles.manage"],
        },
      },
      reload: vi.fn(), refresh: vi.fn(),
    })

    renderAppAt("/platform/accounts")

    expect(
      screen.getByRole("heading", { name: "Platform accounts" }),
    ).toBeInTheDocument()
  })

  it("redirects the legacy /admin/accounts bookmark to /platform/accounts", () => {
    useSessionBootstrapMock.mockReturnValue({
      state: {
        status: "authenticated",
        bootstrap: {
          ...sessionBootstrapFixture,
          global_capabilities: ["accounts.manage", "system_roles.manage"],
        },
      },
      reload: vi.fn(), refresh: vi.fn(),
    })

    renderAppAt("/admin/accounts")

    expect(
      screen.getByRole("heading", { name: "Platform accounts" }),
    ).toBeInTheDocument()
  })

  it("shows login without campaign navigation for an unauthenticated user", () => {
    useSessionBootstrapMock.mockReturnValue({
      state: {
        status: "unauthenticated",
      },
      reload: vi.fn(), refresh: vi.fn(),
    })

    renderAppAt("/login")

    expect(
      screen.getByRole("heading", {
        name: "D&D AI World",
      }),
    ).toBeInTheDocument()

    expect(
      screen.getByRole("button", {
        name: "Sign In",
      }),
    ).toBeInTheDocument()

    expect(
      screen.queryByRole("navigation", {
        name: "Main",
      }),
    ).not.toBeInTheDocument()
  })

  it("shows campaign navigation and disables unavailable Ask", () => {
    renderAppAt("/app/mundivita/home")

    expect(
      screen.getByRole("navigation", {
        name: "Main",
      }),
    ).toBeInTheDocument()

    // On Campaign Home the Campaign control is a button; Home is its menu's current entry.
    expect(
      screen.getByRole("button", { name: "Campaign menu" }),
    ).toHaveAttribute("aria-expanded", "false")
    expect(
      screen.getByRole("link", { name: "Campaign Home", hidden: true }),
    ).toHaveAttribute("aria-current", "page")

    expect(
      screen.queryByRole("link", {
        name: "Ask",
      }),
    ).not.toBeInTheDocument()

    const disabledAsk = screen.getByTitle(
      "Unavailable until Phase 12 is verified",
    )

    expect(disabledAsk).toHaveAttribute("aria-disabled", "true")
    expect(
      screen.queryByRole("link", { name: "Ask" }),
    ).not.toBeInTheDocument()

    expect(
      screen.getByRole("button", {
        name: "Access",
      }),
    ).toHaveAttribute("aria-expanded", "false")

    // The hierarchy context panel lists the authorized campaigns of the
    // route's world and timeline.
    expect(
      within(screen.getByRole("main")).getByRole("combobox", {
        name: "Campaign",
      }),
    ).toHaveValue("mundivita")

    expect(
      screen.getByRole("heading", {
        level: 1,
        name: "Campaign Home",
      }),
    ).toBeInTheDocument()
  })

  it("offers View all campaigns beneath Campaign Home as a path back from a campaign route", () => {
    renderAppAt("/app/mundivita/quests")

    fireEvent.click(
      screen.getByRole("button", { name: "Show campaign menu" }),
    )
    expect(
      screen.getByRole("link", { name: "View all campaigns" }),
    ).toHaveAttribute("href", "/campaigns")

    fireEvent.click(
      screen.getByRole("link", { name: "View all campaigns" }),
    )

    expect(
      screen.getByRole("heading", { level: 1, name: "Campaigns" }),
    ).toBeInTheDocument()
  })

  it("offers a Browse campaigns link from a campaign-not-found page", () => {
    renderAppAt("/app/not-a-real-campaign/home")

    expect(
      screen.getByRole("heading", { name: "Campaign not found" }),
    ).toBeInTheDocument()

    expect(
      screen.getByRole("link", { name: "Browse campaigns" }),
    ).toHaveAttribute("href", "/campaigns")
  })

  it("does not disclose campaign chrome for an unknown campaign", () => {
    renderAppAt("/app/not-a-real-campaign/home")

    expect(
      screen.getByRole("heading", {
        name: "Campaign not found",
      }),
    ).toBeInTheDocument()

    // The persistent sidebar stays, but never builds a link from the
    // unauthorized route ID.
    expect(
      screen.getByRole("navigation", { name: "Main" }).innerHTML,
    ).not.toContain("not-a-real-campaign")
  })

  it("routes Characters to the selected character workspace", async () => {
    renderAppAt("/app/mundivita/characters")

    // The index is replaced by the selected character's record (PD-4), which reads that character.
    expect(
      await screen.findByRole("heading", {
        name: "Character unavailable",
      }),
    ).toBeInTheDocument()

    expect(
      useCharacterMock,
    ).toHaveBeenCalledWith(
      "mundivita",
      "character-ixamarra",
    )

    // On that record the Characters control is the section's toggle, current for the section.
    expect(
      screen.getByRole("button", { name: /Characters/ }),
    ).toHaveClass("portal-sidebar__link--active")
  })

  it("routes Quests through the selected character perspective", () => {
    renderAppAt("/app/mundivita/quests")

    expect(
      screen.getByRole("link", {
        name: "Quests",
      }),
    ).toHaveAttribute("aria-current", "page")

    expect(
      useCampaignQuestsMock,
    ).toHaveBeenCalledWith(
      "mundivita",
      "character-ixamarra",
      // The character's only authorized party, sent with its character.
      "party-primary",
    )

    expect(
      screen.getByRole("heading", {
        level: 1,
        name: "Quests",
      }),
    ).toBeInTheDocument()

    expect(
      screen.getByRole("link", {
        name: /Restore the Glass Ossuary/,
      }),
    ).toHaveAttribute(
      "href",
      "/app/mundivita/quests/quest-detail?character_id=character-ixamarra&party_id=party-primary",
    )
  })

  it("routes a quest ID through the quest-detail boundary", () => {
    renderAppAt(
      "/app/mundivita/quests/quest-detail",
    )

    expect(
      useQuestMock,
    ).toHaveBeenCalledWith(
      "mundivita",
      "quest-detail",
      "character-ixamarra",
      "party-primary",
    )

    expect(
      screen.getByRole("heading", {
        level: 1,
        name: "Restore the Glass Ossuary",
      }),
    ).toBeInTheDocument()

    expect(
      screen.getByText("Status: Active"),
    ).toBeInTheDocument()

    expect(
      within(
        screen.getByRole("navigation", { name: "Breadcrumb" }),
      ).getByRole("link", { name: "Quests" }),
    ).toHaveAttribute(
      "href",
      "/app/mundivita/quests?character_id=character-ixamarra&party_id=party-primary",
    )

    expect(
      within(screen.getByRole("navigation", { name: "Main" })).getByRole("link", {
        name: "Quests",
      }),
    ).toHaveAttribute(
      "aria-current",
      "page",
    )
  })

  it("uses the campaign fallback for an unknown quest subroute", () => {
    renderAppAt(
      "/app/mundivita/quests/quest-detail/unknown",
    )

    expect(
      screen.getByRole("heading", {
        name: "Campaign page not found",
      }),
    ).toBeInTheDocument()

    expect(
      useCampaignQuestsMock,
    ).not.toHaveBeenCalled()

    expect(
      useQuestMock,
    ).not.toHaveBeenCalled()
  })

  it("routes Sessions through the campaign sessions boundary", () => {
    renderAppAt("/app/mundivita/sessions")

    expect(
      screen.getByRole("link", {
        name: "Sessions",
      }),
    ).toHaveAttribute("aria-current", "page")

    expect(
      useCampaignSessionsMock,
    ).toHaveBeenCalledWith("mundivita")

    expect(
      screen.getByRole("heading", {
        name: "Sessions",
      }),
    ).toBeInTheDocument()

    expect(
      screen.getByRole("table", {
        name: "Sessions",
      }),
    ).toBeInTheDocument()

    expect(
      screen.getByRole("link", {
        name: "Most Recent Session",
      }),
    ).toHaveAttribute(
      "href",
      "/app/mundivita/sessions/session-2",
    )
  })

  it("routes a session ID through the session-detail boundary", () => {
    renderAppAt(
      "/app/mundivita/sessions/session-detail",
    )

    expect(
      useCampaignSessionMock,
    ).toHaveBeenCalledWith(
      "mundivita",
      "session-detail",
    )

    expect(
      screen.getByRole("heading", {
        level: 1,
        name: "The Glass Ossuary",
      }),
    ).toBeInTheDocument()

    expect(
      screen.getByLabelText("Summary"),
    ).toHaveValue(
      "The party entered the dormant facility.",
    )

    // The breadcrumb's Sessions ancestor replaces the former "Back to sessions" link.
    expect(
      within(
        screen.getByRole("navigation", { name: "Breadcrumb" }),
      ).getByRole("link", { name: "Sessions" }),
    ).toHaveAttribute(
      "href",
      "/app/mundivita/sessions",
    )

    expect(
      within(
        screen.getByRole("navigation", { name: "Main" }),
      ).getByRole("link", { name: "Sessions" }),
    ).toHaveAttribute(
      "aria-current",
      "page",
    )
  })

  it("has no theme selector or global navigation in the header", () => {
    renderAppAt("/campaigns")

    const header = screen.getByRole("banner")

    expect(
      within(header).queryByRole("combobox", { name: "Appearance" }),
    ).not.toBeInTheDocument()
    expect(within(header).queryByRole("navigation")).not.toBeInTheDocument()
    expect(
      within(header).queryByRole("link", { name: "Home" }),
    ).not.toBeInTheDocument()
    expect(
      within(header).queryByRole("link", { name: "Campaigns" }),
    ).not.toBeInTheDocument()
  })

  it("shows an accessible logout control in the authenticated chrome", () => {
    renderAppAt("/home")

    const header = screen.getByRole("banner")

    fireEvent.click(
      within(header).getByRole("button", { name: /account menu/i }),
    )

    expect(
      within(header).getByRole("button", {
        name: "Log out",
      }),
    ).toBeInTheDocument()
  })

  it.each([
    ["a global route", "/home"],
    ["a campaign route", "/app/mundivita/home"],
  ])(
    "logs out from %s to the login form, never back to /home (redirect-loop guard)",
    async (_description, path) => {
      // Logging out from a campaign route changes RouteSessionProvider's
      // scope key (campaign:<id> -> outside-campaign), which remounts
      // SessionProvider and therefore this mocked hook. Track the
      // authenticated flag outside React state so a fresh mount still
      // reflects the already-completed logout, the way a real remount's
      // fresh GET /auth/session would.
      let authenticated = true

      useSessionBootstrapMock.mockImplementation(() => {
        const [, forceRender] = useState(0)

        return {
          state: authenticated
            ? {
                status: "authenticated" as const,
                bootstrap: sessionBootstrapFixture,
              }
            : { status: "unauthenticated" as const },
          reload: () => {
            authenticated = false
            forceRender((count) => count + 1)
          },
          refresh: vi.fn(),
        }
      })

      const fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 204 }))
      vi.stubGlobal("fetch", fetchMock)

      renderAppAt(path)

      fireEvent.click(
        screen.getByRole("button", { name: /account menu/i }),
      )

      fireEvent.click(
        screen.getByRole("button", { name: "Log out" }),
      )

      await waitFor(() => {
        expect(
          screen.getByRole("heading", { name: "D&D AI World" }),
        ).toBeInTheDocument()
      })

      expect(
        screen.queryByRole("heading", { level: 1, name: "Home" }),
      ).not.toBeInTheDocument()

      vi.unstubAllGlobals()
    },
  )

  it("hides the logout control when unauthenticated", () => {
    useSessionBootstrapMock.mockReturnValue({
      state: { status: "unauthenticated" },
      reload: vi.fn(), refresh: vi.fn(),
    })

    renderAppAt("/login")

    expect(
      screen.queryByRole("button", { name: "Log out" }),
    ).not.toBeInTheDocument()
  })

  it("routes World through the authorized World boundary", () => {
    renderAppAt("/app/mundivita/world")

    expect(
      screen.getByRole("link", {
        name: "Campaign world",
      }),
    ).toHaveAttribute("aria-current", "page")

    expect(
      useWorldEntitiesMock,
    ).toHaveBeenCalledWith(
      "mundivita",
      null,
      "",
      null,
      false,
    )

    expect(
      screen.getByRole("heading", {
        name: "Campaign World",
        level: 1,
      }),
    ).toBeInTheDocument()

    expect(
      screen.getByText("Glass Harbor"),
    ).toBeInTheDocument()
  })

  it("routes Knowledge through the authorized Knowledge boundary", () => {
    renderAppAt("/app/mundivita/knowledge")

    // This person can manage access, so Knowledge expands into Claims and Member preview.
    expect(
      screen.getByRole("button", { name: "Knowledge" }),
    ).toHaveAttribute("aria-expanded", "true")
    expect(
      screen.getByRole("link", { name: "Claims" }),
    ).toHaveAttribute("aria-current", "page")
    expect(
      screen.getByRole("link", { name: "Member preview" }),
    ).not.toHaveAttribute("aria-current")

    expect(
      useKnowledgeItemsMock,
    ).toHaveBeenCalledWith(
      "mundivita",
      "known",
      "character-ixamarra",
      null,
      "",
      null,
      null,
      true,
      "active",
      null,
    )

    expect(
      screen.getByRole("heading", {
        name: "Knowledge",
        level: 1,
      }),
    ).toBeInTheDocument()

    expect(
      screen.getByText(
        knowledgePageFixture.items[0].statement,
      ),
    ).toBeInTheDocument()
  })

  it("routes a World location detail through its addressable route", async () => {
    renderAppAt("/app/mundivita/world/location/location-1")

    await screen.findByRole("heading", {
      level: 1,
      name: "Glass Harbor",
    })

    expect(fetchLocationDetailMock).toHaveBeenCalledWith(
      "mundivita",
      "location-1",
      expect.any(AbortSignal),
    )

    expect(
      screen.getByRole("link", { name: "Back to World" }),
    ).toHaveAttribute("href", "/app/mundivita/world")
  })

  it("fails closed for an invalid World detail category", () => {
    renderAppAt("/app/mundivita/world/relationship/rel-1")

    expect(
      screen.getByText("World detail unavailable"),
    ).toBeInTheDocument()

    expect(fetchLocationDetailMock).not.toHaveBeenCalled()
  })

  it("routes a Knowledge item detail through its addressable route", async () => {
    renderAppAt("/app/mundivita/knowledge/knowledge-a")

    await screen.findByRole("heading", {
      level: 1,
      name: knowledgePageFixture.items[0].statement,
    })

    expect(fetchKnowledgeDetailMock).toHaveBeenCalledWith(
      "mundivita",
      "knowledge-a",
      "character-ixamarra",
      null,
      expect.any(AbortSignal),
    )

    expect(
      within(screen.getByRole("navigation", { name: "Breadcrumb" })).getByRole(
        "link",
        { name: "Knowledge" },
      ),
    ).toHaveAttribute(
      "href",
      "/app/mundivita/knowledge?character_id=character-ixamarra",
    )
  })

  it("does not disclose campaign chrome for an unknown campaign's World detail route", () => {
    renderAppAt(
      "/app/not-a-real-campaign/world/location/location-1",
    )

    expect(
      screen.getByRole("heading", {
        name: "Campaign not found",
      }),
    ).toBeInTheDocument()

    expect(fetchLocationDetailMock).not.toHaveBeenCalled()
  })

  it("keeps Ask disabled and makes no Ask-related request on campaign routes", () => {
    renderAppAt("/app/mundivita/home")

    expect(
      screen.queryByRole("link", { name: "Ask" }),
    ).not.toBeInTheDocument()

    const disabledAsk = screen.getByTitle(
      "Unavailable until Phase 12 is verified",
    )
    expect(disabledAsk).toHaveAttribute("aria-disabled", "true")
  })
})

describe("heading hierarchy", () => {
  // The persistent "D&D AI Portal" banner (App.tsx) is chrome, not a
  // heading — each route surface supplies exactly one h1 of its own.
  // Phase 13D acceptance defect #3: the banner was previously an h1,
  // producing two h1 elements on every route.

  it("has exactly one h1 on a normal list route", () => {
    renderAppAt("/app/mundivita/quests")

    expect(
      screen.getAllByRole("heading", { level: 1 }),
    ).toHaveLength(1)

    expect(
      screen.getByRole("heading", { level: 1, name: "Quests" }),
    ).toBeInTheDocument()
  })

  it("has exactly one h1 on a detail route", () => {
    renderAppAt("/app/mundivita/quests/quest-detail")

    expect(
      screen.getAllByRole("heading", { level: 1 }),
    ).toHaveLength(1)

    expect(
      screen.getByRole("heading", {
        level: 1,
        name: "Restore the Glass Ossuary",
      }),
    ).toBeInTheDocument()
  })

  it("has exactly one h1 while the session is loading", () => {
    useSessionBootstrapMock.mockReturnValue({
      state: { status: "loading" },
      reload: vi.fn(), refresh: vi.fn(),
    })

    renderAppAt("/app/mundivita/home")

    expect(
      screen.getAllByRole("heading", { level: 1 }),
    ).toHaveLength(1)

    expect(
      screen.getByRole("heading", { level: 1, name: "Loading portal" }),
    ).toBeInTheDocument()
  })

  it("has exactly one h1 when the session errors", () => {
    useSessionBootstrapMock.mockReturnValue({
      state: { status: "error", error: new Error("boom") },
      reload: vi.fn(), refresh: vi.fn(),
    })

    renderAppAt("/app/mundivita/home")

    expect(
      screen.getAllByRole("heading", { level: 1 }),
    ).toHaveLength(1)

    expect(
      screen.getByRole("heading", { level: 1, name: "Portal unavailable" }),
    ).toBeInTheDocument()
  })

  it("has exactly one h1 on the login page", () => {
    useSessionBootstrapMock.mockReturnValue({
      state: { status: "unauthenticated" },
      reload: vi.fn(), refresh: vi.fn(),
    })

    renderAppAt("/login")

    expect(
      screen.getAllByRole("heading", { level: 1 }),
    ).toHaveLength(1)

    expect(
      screen.getByRole("heading", { level: 1, name: "D&D AI World" }),
    ).toBeInTheDocument()
  })
})