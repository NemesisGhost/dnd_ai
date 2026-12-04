import '@testing-library/jest-dom/vitest'
import { cleanup, configure } from '@testing-library/react'
import { afterEach, vi } from 'vitest'

afterEach(() => {
  cleanup()
})

// The default 1s for findBy*/waitFor is too tight for a loaded CI runner; a lookup that is going
// to succeed does so as soon as it can, so a longer ceiling only slows genuine failures.
configure({ asyncUtilTimeout: 8000 })

// `vi.waitFor` is Vitest's own helper: `configure` does not reach it, and its default ceiling is 1s. Give it the same
// ceiling as Testing Library's waits (a refused-release focus check timed out at 1.05s on a loaded CI runner). An
// explicit timeout or number still wins, and the polling interval is unchanged.
const viWaitFor = vi.waitFor
vi.waitFor = ((callback, options) =>
  viWaitFor(callback, typeof options === 'number' ? options : { timeout: 8000, ...options })) as typeof vi.waitFor
