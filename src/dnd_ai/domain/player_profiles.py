"""Campaign-scoped character player profiles: the field vocabulary and the read rule
(P03-A slice A5a, docs/delivery/player-profile-design.md, decisions D13-D18).

A *player profile* is narrative a character's controllers write, per campaign, for the campaign's
GMs and for the character's eligible controllers. It is not world canon and not a GM-private store.
A5 is infrastructure: nothing in `src/` writes the profile tables (D18); the writer arrives with
P03-B.

**The read rule** (`may_read_player_profile`) is a disjunction of two *independent* branches.

- The GM branch is exactly `has_effective_character_canon_edit` (D15): the role `canon.edit` in the
  route's campaign, with no whole-character deny and no `canon.edit` deny on the character. Reveal
  authority confers nothing here, and neither does an `allow` grant of `canon.edit`.
- The controller branch (P15-C12-S01-T01, ADR 0021 section 2.5) admits the caller's live, in-effect
  control assignment of the character (`AccessContext.control_assignments`), whose matrix entry
  holds `character.view_player_profile`, unless the character carries a whole-character deny. It does
  **not** require `canon.edit`; it is OR-ed in beside the GM branch and never nested inside it. It
  reads no role capability, no `allow` grant and no legacy relationship row, so a role, a relationship
  type or a grant cannot confer it. `may_edit_player_profile_as_controller` is the same judgement for
  `character.edit_player_profile`; the edit rule is not a controller operation and is not checked
  against `CONTROLLER_OPERATIONS`.

The rule never consults the character's kind, a relationship type or a world role. Classification
(`CHARACTER_VISIBLE`) describes the content and grants no permission.

`boundaries` and `profile_notes` are not copy-eligible: no structured publication may carry them.
Nothing here prevents an authorized reader from retyping what they read into a public field.
"""

import uuid
from typing import Final

from .access import (
    CONTROL_ASSIGNMENT_CAPABILITIES,
    CONTROLLER_PROFILE_EDIT,
    CONTROLLER_PROFILE_READ,
    AccessContext,
)
from .errors import SafeMessageError
from .public_profiles import (
    LEGACY_ORIGINS,
    ORIGIN_PLAYER_PROFILE,
    PUBLIC_PROFILE_TEXT_MAX_LENGTH,
    has_effective_character_canon_edit,
    whole_character_denied,
)

PLAYER_PROFILE_TEXT_MAX_LENGTH: Final = PUBLIC_PROFILE_TEXT_MAX_LENGTH

# (internal code, label, copy eligible), in sort order. Pinned against migration 147's lookup by a
# unit test and a database test.
_FIELD_TABLE: Final = (
    ("portrayal_guidance", "Portrayal guidance", True),
    ("personality", "Personality", True),
    ("ideals", "Ideals", True),
    ("bonds", "Bonds", True),
    ("flaws", "Flaws", True),
    ("goals", "Goals", True),
    ("fears", "Fears", True),
    ("loyalties", "Loyalties", True),
    ("boundaries", "Boundaries", False),
    ("speech_patterns", "Speech patterns", True),
    ("profile_notes", "Notes for the GM and controllers", False),
)

PLAYER_PROFILE_FIELDS: Final = tuple(code for code, _label, _eligible in _FIELD_TABLE)
PLAYER_PROFILE_FIELD_LABELS: Final = {code: label for code, label, _eligible in _FIELD_TABLE}
COPY_ELIGIBLE_PLAYER_PROFILE_FIELDS: Final = tuple(
    code for code, _label, eligible in _FIELD_TABLE if eligible
)


def player_profile_receipt_codes(value: object) -> list[str] | None:
    """`changed_fields` as the controller edit's stored receipt may hold it (P15-C12-S01-T02, review F1): the list
    itself when it is a list or tuple of distinct codes from `PLAYER_PROFILE_FIELDS`, otherwise `None`, meaning the
    key is not stored at all. A receipt therefore never carries profile text or any other string."""
    if not isinstance(value, list | tuple):
        return None
    codes = list(value)
    if len(set(codes)) != len(codes) or not all(
        isinstance(code, str) and code in PLAYER_PROFILE_FIELDS for code in codes
    ):
        return None
    return codes


def may_read_player_profile_as_gm(access: AccessContext, character_id: uuid.UUID) -> bool:
    """The GM branch (D15): effective character-scoped `canon.edit`, nothing else."""
    return has_effective_character_canon_edit(access, character_id)


def _controller_holds(access: AccessContext, character_id: uuid.UUID, code: str) -> bool:
    """Whether the caller's in-effect control assignment of the character confers `code`, with no
    whole-character deny. Reads only `control_assignments`, the matrix and the whole-character deny."""
    assignment = access.control_assignments.get(character_id)
    return (
        assignment is not None
        and code in CONTROL_ASSIGNMENT_CAPABILITIES[assignment.role]
        and not whole_character_denied(access, character_id)
    )


def may_read_player_profile_as_controller(access: AccessContext, character_id: uuid.UUID) -> bool:
    """The controller read branch: a live, in-effect assignment of the character whose role confers
    `character.view_player_profile`, and no whole-character deny. Independent of `canon.edit`."""
    return _controller_holds(access, character_id, CONTROLLER_PROFILE_READ)


def may_edit_player_profile_as_controller(access: AccessContext, character_id: uuid.UUID) -> bool:
    """The controller edit rule: a live, in-effect assignment of the character whose role confers
    `character.edit_player_profile`, and no whole-character deny. Not a controller operation."""
    return _controller_holds(access, character_id, CONTROLLER_PROFILE_EDIT)


def may_read_player_profile(access: AccessContext, character_id: uuid.UUID) -> bool:
    """Whether the caller may read the character's player profile in the access context's campaign.

    A disjunction of two independent branches: the GM branch, or the controller branch. The
    controller branch does not require `canon.edit`."""
    return may_read_player_profile_as_gm(access, character_id) or (
        may_read_player_profile_as_controller(access, character_id)
    )


# --- the per-origin source rule (A5b, decision D16) ---------------------------------------------------

SOURCE_RULE_LEGACY = "legacy"
SOURCE_RULE_PLAYER_PROFILE = "player_profile"


def source_rule_for_origin(origin_code: str) -> str | None:
    """Which source-read rule governs a restricted draft field of this origin, or `None` when the
    origin is not restricted (`authored`). Legacy origins keep `may_read_legacy_source` (by kind,
    D7-e); `player_profile` uses `may_read_player_profile`. A field is judged by its own origin, so a
    draft holding one of each is evaluated per field."""
    if origin_code in LEGACY_ORIGINS:
        return SOURCE_RULE_LEGACY
    if origin_code == ORIGIN_PLAYER_PROFILE:
        return SOURCE_RULE_PLAYER_PROFILE
    return None


# --- the copy's refusals (A5c, section 9.3) -------------------------------------------------------------
# Reached only after the read rule passed, so each says only what the caller was already allowed to see.
# Messages are fixed text: no message is built from profile content.


class PlayerProfileMissingError(SafeMessageError):
    """The character has no player profile in this campaign (409)."""

    safe_status_code = 409
    safe_error_code = "player_profile_missing"
    safe_message = "This character has no player profile in this campaign."


class PlayerProfileSourceChangedError(SafeMessageError):
    """The profile moved past the version the caller read (409). Nothing was written."""

    safe_status_code = 409
    safe_error_code = "player_profile_source_changed"
    safe_message = "The player profile changed. Reload it and try again."


class PlayerProfileFieldEmptyError(SafeMessageError):
    """The named player-profile field holds no text in the version the caller read (409)."""

    safe_status_code = 409
    safe_error_code = "player_profile_field_empty"
    safe_message = "That player-profile field is empty."


class PlayerProfileEditDeniedError(SafeMessageError):
    """The caller may read the character's player profile but holds no live control of the character (403).
    The caller can already read the profile, so the fixed message discloses nothing (RC-3)."""

    safe_status_code = 403
    safe_error_code = "player_profile_edit_denied"
    safe_message = "You may not edit this character's player profile."
