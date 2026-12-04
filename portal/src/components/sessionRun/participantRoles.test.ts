import { describe, expect, it } from "vitest"
import { rolesForKind, selectedRole } from "./participantRoles"

const CATALOG = {
  player_character: ["player_character", "npc", "guest"],
  npc: ["npc", "player_character", "guest"],
  character: ["npc", "player_character", "guest"],
}

describe("participant roles", () => {
  it("reads the roles from the server catalog, none for an unlisted kind or a missing catalog", () => {
    expect(rolesForKind(CATALOG, "npc")).toEqual(["npc", "player_character", "guest"])
    expect(rolesForKind(CATALOG, "character")).toEqual(["npc", "player_character", "guest"])
    expect(rolesForKind({ npc: ["npc", "guest"] }, "character")).toEqual([])
    expect(rolesForKind(CATALOG, null)).toEqual([])
    expect(rolesForKind(undefined, "npc")).toEqual([])
  })

  // P15-C14-S03-T02 (OD-C14-2): the chosen role whenever it is offered, whatever the kind; the first
  // offered role otherwise; nothing when nothing is offered.
  it("submits the chosen role when it is offered, otherwise the first offered role", () => {
    const pc = CATALOG.player_character
    expect(selectedRole(pc, null)).toBe("player_character")
    expect(selectedRole(pc, "npc")).toBe("npc")
    expect(selectedRole(pc, "guest")).toBe("guest")
    expect(selectedRole(["npc", "guest"], "player_character")).toBe("npc")
    expect(selectedRole([], "guest")).toBe("")
  })
})
