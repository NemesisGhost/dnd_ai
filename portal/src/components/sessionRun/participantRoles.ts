import type { CharacterKind } from "../../types/character"

export const ROLE_LABEL: Readonly<Record<string, string>> = {
    player_character: "Player character",
    npc: "NPC",
    guest: "Guest",
}

// The roles a character may take, from the server's catalog (never from this file): since
// P15-C14 (OD-C14-2) every character kind is offered every role, its own first. A kind the
// catalog doesn't list has none, and so does a session without a catalog.
export function rolesForKind(
    catalog: Readonly<Record<string, readonly string[]>> | null | undefined,
    kind: CharacterKind | null,
): readonly string[] {
    return kind === null ? [] : (catalog?.[kind] ?? [])
}

// The role to submit: the GM's chosen role whenever it is offered for the chosen character,
// whatever its kind; otherwise the first offered role; nothing when nothing is offered. The role
// is never derived from the character's kind or its controller.
export function selectedRole(roles: readonly string[], chosen: string | null): string {
    return chosen !== null && roles.includes(chosen) ? chosen : (roles[0] ?? "")
}
