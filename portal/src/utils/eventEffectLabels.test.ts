import { describe, expect, it } from "vitest"
import { effectLabel } from "./eventEffectLabels"

// F-C22-051: a dungeon state change, a temporary hit point change and a resource adjustment were listed
// under "What it changed" by their stored column names.
describe("effectLabel", () => {
    it.each([
        ["location_is_searched", "Searched"],
        ["location_is_destroyed", "Destroyed"],
        ["location_alarm_level", "Alarm level"],
        ["location_condition_notes", "Condition notes"],
        ["connection_status_id", "Connection"],
        ["feature_is_destroyed", "Feature destroyed"],
        ["feature_condition_notes", "Feature condition notes"],
        ["hazard_status_id", "Hazard"],
        ["interactable_status_id", "Interactable"],
        ["temporary_hit_points", "Temporary hit points"],
        ["current_amount", "Resource amount"],
    ])("words %s as %s", (component, words) => {
        expect(effectLabel(component)).toBe(words)
    })

    it("still reads an unknown component without underscores", () => {
        expect(effectLabel("something_new")).toBe("something new")
    })
})
