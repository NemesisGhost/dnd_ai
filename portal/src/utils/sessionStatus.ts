const PLAY_STATUS_LABEL: Readonly<Record<string, string>> = {
    unscheduled: "Not scheduled",
    scheduled: "Scheduled",
    in_progress: "In progress",
    completed: "Completed",
}

// The status a person reads for a session: how far its play has got, with archived marked. The
// lifecycle code (`status_code`) stays "active" for a completed session, so it is never shown.
export function sessionStatusLabel(session: { play_status?: string | null; status_code: string }): string {
    const play = PLAY_STATUS_LABEL[session.play_status ?? "unscheduled"] ?? "Not scheduled"
    return session.status_code === "archived" ? `${play} (archived)` : play
}

// The same status for a summary that carries only the start and end times. With no planned date it cannot
// tell a scheduled session from an unscheduled one, so both read "Not started".
export function sessionProgressLabel(session: {
    started_at: string | null
    ended_at: string | null
    status_code: string
}): string {
    const progress = session.ended_at !== null ? "Completed" : session.started_at !== null ? "In progress" : "Not started"
    return session.status_code === "archived" ? `${progress} (archived)` : progress
}
