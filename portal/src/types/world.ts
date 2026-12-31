import type { RecordAuthoring } from "../utils/recordAuthoring"
import type { EventExplanation } from "./eventExplanation"

export type WorldCategory =
    | "location"
    | "character"
    | "organization"
    | "religion"
    | "item"
    | "event"

export interface WorldEntityCard {
    entity_id: string
    category: WorldCategory
    entity_type_code: string
    name: string
    summary: string | null
    // Present from the server; anything other than canon/active is a preview
    // row only a canon.edit holder asked for.
    canon_status?: string
    lifecycle_status?: string
}

export interface WorldEntityPage {
    items: WorldEntityCard[]
    next_cursor: string | null
}

// Authorized totals per World category for one search, over every page.
export interface WorldCategoryCounts {
    counts: Record<WorldCategory, number>
    total: number
}

export interface WorldEntitySearchParameters {
    category: WorldCategory | null
    query: string
    cursor?: string | null
    limit?: number
    // GM preview: also list drafts, superseded and archived records.
    includeHidden?: boolean
    // Narrows the People category to one character type before paging. The server
    // accepts it only with category "character".
    characterType?: CharacterType
    // Narrows the listing to these entity type codes before paging (repeatable). Each must be a
    // type of the requested category; the server refuses others.
    entityTypes?: readonly string[]
}

export type CharacterType = "npc" | "player_character"

// World categories with an independently loadable, audience-safe detail
// contract (docs/reference/portal-style.md §10.2). "organization" joined in Phase 15.1 with
// the audience-safe World Explorer organization detail; "relationship" is still
// excluded (no authored relationships until Phase 15.2).
export type WorldDetailCategory =
    | "location"
    | "character"
    | "organization"
    | "religion"
    | "item"
    | "event"

export function isWorldDetailCategory(
    value: string,
): value is WorldDetailCategory {
    return (
        value === "location" ||
        value === "character" ||
        value === "organization" ||
        value === "religion" ||
        value === "item" ||
        value === "event"
    )
}

export interface LocationCrumb {
    location_id: string
    name: string
    location_type_code: string
}

// The record that replaced this one, named only when the reader may open it.
export interface SupersededBy {
    entity_id: string
    name: string
}

export interface LocationDetail {
    // What the caller may do to this record, resolved by the server (utils/recordAuthoring).
    authoring?: RecordAuthoring
    location_id: string
    name: string
    summary: string | null
    location_type_code: string
    parent_location_id: string | null
    breadcrumbs: LocationCrumb[]
    population: number | null
    building_use: string | null
    danger_level: number | null
    is_searched: boolean | null
    is_destroyed: boolean | null
    alarm_level: number | null
    condition_notes: string | null
    superseded_by?: SupersededBy | null
}

// One place from the "places within" read: where it sits below the parent is `path` (the visible
// places between them, top to bottom; empty for a direct child).
export interface LocationChild {
    location_id: string
    name: string
    location_type_code: string
    summary: string | null
    canon_status: string
    lifecycle_status: string
    path: LocationCrumb[]
}

export interface LocationChildrenPage {
    items: LocationChild[]
    next_cursor: string | null
}

export interface OrganizationLink {
    entity_id: string
    name: string
}

// Audience-safe: never the GM-only notes, and a link is present only when the
// caller may see the record it names.
export interface OrganizationDetail {
    authoring?: RecordAuthoring
    organization_id: string
    name: string
    summary: string | null
    kind_code: string
    organization_type_code: string
    public_description: string | null
    parent: OrganizationLink | null
    headquarters: OrganizationLink | null
    religion: OrganizationLink | null
    status_code: string | null
    // When the latest recorded status takes effect. Absent from an older server.
    status_effective?: string | null
    status_takes_effect_later?: boolean
    // Display text only, never a world-time id. Absent from an older server.
    founded?: string | null
    dissolved?: string | null
    // The public subtype text of a government or a political faction.
    government_form?: string | null
    ideology?: string | null
    canon_status?: string
    lifecycle_status?: string
    superseded_by?: SupersededBy | null
}

export interface ReligionDetail {
    authoring?: RecordAuthoring
    religion_id: string
    name: string
    summary: string | null
    pantheon_structure: string | null
    serving_organization_ids: string[]
    superseded_by?: SupersededBy | null
}

export interface ItemDetail {
    authoring?: RecordAuthoring
    item_instance_id: string
    name: string
    summary: string | null
    item_definition_id: string | null
    origin_notes: string | null
    quantity: number | null
    condition_percentage: number | null
    charges_current: number | null
    charges_maximum: number | null
    is_equipped: boolean | null
    is_destroyed: boolean | null
}

export interface EventParticipant {
    entity_id: string
    role_code: string | null
}

export interface EventLocationRole {
    location_id: string
    role: string | null
}

export interface EventDetail {
    event_id: string
    name: string
    summary: string | null
    event_type_code: string
    event_status_code: string
    world_time_id: string
    details: string | null
    session_id: string | null
    participants: EventParticipant[]
    locations: EventLocationRole[]
    // What happened, to whom and when (CP-9a). Absent from older servers.
    explanation?: EventExplanation | null
}