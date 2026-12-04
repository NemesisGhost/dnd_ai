"""Which characters may take part in a session, and in which roles (Phase 15 CP-1; P15-C14-S03-T01).

A participant's *role in the session* is not the character's identity. Identity is the entity kind (`npc`,
`player_character` or the bare `character`); the session role says how the character takes part. Since P15-C14
(ADR 0021 §1.4, plan §3.4; OD-C14-2, owner-approved 2026-12-03) eligibility is by lifecycle, not kind: any character
entity of the session's world that is `canon` and `active` may take part, and the GM may choose any of the
participation roles for it. The chosen role is recorded as chosen, independently of who controls the character;
no reader derives it from the kind or from current control. Observer, controller and GM are account roles in the
access model and are never participation roles.

The command validates with this policy and the session read model publishes it, so the form can only offer what
the server accepts. The catalog keeps its shape (character kind → roles), with the kind's own role first so an
existing client that submits the first role keeps its behavior; a bare `character` lists `npc` first.
"""

from __future__ import annotations

from dnd_ai.domain.session_authoring import PARTICIPATION_ROLES

# Character entity kinds that can be session participants (any of them, subject to lifecycle).
PARTICIPANT_KINDS: tuple[str, ...] = ("player_character", "npc", "character")

# The role listed first for each kind: its own role, `npc` for a bare character.
_FIRST_ROLE: dict[str, str] = {
    "player_character": "player_character",
    "npc": "npc",
    "character": "npc",
}


def participant_roles_for_kind(character_kind: str | None) -> tuple[str, ...]:
    """The roles a character of this kind may take: every participation role, the kind's own role first; none for
    a kind that is not a character."""
    if character_kind not in PARTICIPANT_KINDS:
        return ()
    first = _FIRST_ROLE[character_kind]
    return (first, *(role for role in PARTICIPATION_ROLES if role != first))


def participant_role_options() -> dict[str, list[str]]:
    """The catalog published to clients, keyed by character kind."""
    return {kind: list(participant_roles_for_kind(kind)) for kind in PARTICIPANT_KINDS}


__all__ = ["PARTICIPANT_KINDS", "participant_role_options", "participant_roles_for_kind"]
