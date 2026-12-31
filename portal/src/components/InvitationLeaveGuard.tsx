import { useEffect } from "react"
import { useUnsavedChangesGuard } from "../hooks/useUnsavedChangesGuard"
import { ConfirmDialog } from "./authoring/ConfirmDialog"

interface Props {
    // An issue still unanswered, or whose answer was lost.
    unresolved: "pending" | "uncertain" | null
    // The one-time token is on screen.
    tokenShown: boolean
}

// F-C22-003 (decision D-4): an invitation token is shown once, so leaving while an issue is unresolved
// or the token is on screen asks first, and so does closing the tab. Nothing of the token is repeated.
export function InvitationLeaveGuard({ unresolved, tokenShown }: Props) {
    const atRisk = unresolved !== null || tokenShown
    const guard = useUnsavedChangesGuard(atRisk)
    // A held departure whose issue is then refused has nothing left to ask about: stay, so the
    // refusal is seen.
    const { blocked, stay } = guard
    useEffect(() => {
        if (blocked && !atRisk) stay()
    }, [blocked, atRisk, stay])
    const dialog =
        unresolved === "pending"
            ? {
                  title: "Leave while the invitation is being issued?",
                  description: "It may still be issued, and its token will not be shown.",
              }
            : tokenShown
              ? {
                    title: "Leave without the invitation token?",
                    description: "It is shown once and cannot be recovered later.",
                }
              : {
                    title: "Leave without knowing whether the invitation was issued?",
                    description:
                        "It may already be issued, and its token cannot be shown again. Check the outstanding invitations before issuing another.",
                }
    return (
        <ConfirmDialog
            open={blocked && atRisk}
            title={dialog.title}
            description={dialog.description}
            confirmLabel="Leave"
            cancelLabel="Stay"
            onConfirm={guard.discard}
            onCancel={stay}
        />
    )
}
