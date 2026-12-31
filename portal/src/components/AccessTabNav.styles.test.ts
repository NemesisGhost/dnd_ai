import { readFileSync } from "node:fs"
import { resolve } from "node:path"
import { describe, expect, it } from "vitest"

// jsdom does not lay a page out, so this pins the one declaration that keeps the Access tabs from widening the
// page at narrow widths. The layout itself is checked in a real browser.
describe("Access tab bar", () => {
    it("wraps its tabs", () => {
        const css = readFileSync(resolve(process.cwd(), "src/App.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "")
        const rule = css.match(/\.access-tab-nav__list\s*\{([^}]*)\}/)
        expect(rule?.[1]).toMatch(/flex-wrap:\s*wrap/)
    })
})
