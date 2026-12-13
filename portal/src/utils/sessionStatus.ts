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
