"""The controller-operation allow-list and rule (P15-C20-S01-T02; plan §3.1; ADR 0021 §2.5, §2.5a, §2.8, §2.9).

A **controller operation** is one named mechanical change a player may make to a character they control, in the
campaign whose route they call. The allow-list below is closed: S02 and S03 extend it in their own tasks and nothing
else may. Each code is the name of the canonical command the controller intent shares its implementation with (ADR
§2.8); a controller never reaches a canonical command, its route or its authorization, and `canon.edit` confers
nothing here (a GM uses the canonical route).

**The rule** (`controller_operation_refusal`), judged on one `AccessContext`, for `(character_id, operation_code)`:

1. a whole-character `campaign.view` deny: the non-disclosing 404;
2. the operation is in `CONTROLLER_OPERATIONS`, **and** the caller holds an in-effect control assignment of the
   character whose matrix entry holds `character.edit_mechanical_state`, **and** no `deny` of
   `character.edit_mechanical_state` targets the character: allowed;
3. otherwise, a caller who may still discover the character: 403 `controller_operation_denied`;
4. otherwise: the non-disclosing 404.

The rule reads only `control_assignments`, the matrix, the allow-list and grant denies. A role, a legacy relationship
row of any type, a revelation, a resource-grant `allow` and `canon.edit` confer nothing. A `deny` of
`character.edit_mechanical_state` blocks every controller mechanical operation on that character (the finest deny the
grant model has, ADR §2.9); it does not affect reads, the profile edit or the GM's canonical commands.
"""

import uuid
from typing import Final

from .access import CONTROL_ASSIGNMENT_CAPABILITIES, AccessContext
from .errors import DomainAuthorizationError, SafeMessageError
from .public_profiles import holds_character_view_tier, whole_character_denied

#: The closed allow-list (plan §3.1). S01's two codes, S02's resource (T01) and condition (T02) codes, and S03-T02's four
#: equipment and attunement codes: the nine C20 codes.
CONTROLLER_OPERATIONS: Final[frozenset[str]] = frozenset(
    {
        "adjust_hit_points",
        "set_temporary_hit_points",
        "adjust_character_resource",
        "apply_character_condition",
        "remove_character_condition",
        "equip_item",
        "unequip_item",
        "attune_item",
        "end_item_attunement",
    }
)

#: The matrix capability every controller mechanical operation needs (a `character_id` grant target).
CONTROLLER_MECHANICAL_STATE: Final = "character.edit_mechanical_state"

#: The two named intents and the operation each performs; also their idempotency command names.
INTENT_ADJUST_HIT_POINTS: Final = "controller_adjust_hit_points"
INTENT_SET_TEMPORARY_HIT_POINTS: Final = "controller_set_temporary_hit_points"
INTENT_ADJUST_CHARACTER_RESOURCE: Final = "controller_adjust_character_resource"
INTENT_APPLY_CHARACTER_CONDITION: Final = "controller_apply_character_condition"
INTENT_REMOVE_CHARACTER_CONDITION: Final = "controller_remove_character_condition"
INTENT_EQUIP_ITEM: Final = "controller_equip_item"
INTENT_UNEQUIP_ITEM: Final = "controller_unequip_item"
INTENT_ATTUNE_ITEM: Final = "controller_attune_item"
INTENT_END_ITEM_ATTUNEMENT: Final = "controller_end_item_attunement"

#: Bounds shared by the request models (plan §3.3, R9).
CONTROLLER_DETAILS_MAX_LENGTH: Final = 1000


class ControllerCharacterNotFoundError(DomainAuthorizationError):
    """The character is not visible to the caller, is in another world, is not a character or does not exist:
    indistinguishable (the fixed 404 of the character read)."""


class ControllerOperationDeniedError(SafeMessageError):
    """The caller can discover the character but holds no live, in-effect control of it that confers this operation
    (403). The caller can already see the character, so the fixed message discloses nothing."""

    safe_status_code = 403
    safe_error_code = "controller_operation_denied"
    safe_message = "You may not change this character here."


class ControllerClockRequiredError(SafeMessageError):
    """A controller change is recorded at the campaign's effective clock, and the campaign has none (409). An ongoing
    assignment still authorizes; the event needs a world time the caller never chooses."""

    safe_status_code = 409
    safe_error_code = "clock_required"
    safe_message = "Set the campaign time before changing this character."


class ConditionNotSelfManageableError(SafeMessageError):
    """The campaign's GM has not designated the condition self-manageable (403). The caller already holds the
    controller operation and may read the designation list, so the fixed message discloses nothing. It is also the
    answer for an unknown id or another ruleset version's condition: none of those is designated."""

    safe_status_code = 403
    safe_error_code = "condition_not_self_manageable"
    safe_message = "This condition is not self-manageable here."


def mechanical_state_denied(access: AccessContext, character_id: uuid.UUID) -> bool:
    """A `deny` of `character.edit_mechanical_state` on the character. Both target keys are read, `character_id` (where
    the grant model creates it) and `entity_id`, so a stray raw row fails closed (the `canon.edit` deny pattern)."""
    return any(
        access.grant_effects.get((key, character_id), {}).get(CONTROLLER_MECHANICAL_STATE) == "deny"
        for key in ("character_id", "entity_id")
    )


def controller_holds_operation(
    access: AccessContext, character_id: uuid.UUID, operation_code: str
) -> bool:
    """Step 2 of the rule, and nothing else: the operation is allow-listed, the caller's in-effect assignment confers
    `character.edit_mechanical_state`, no whole-character deny and no capability deny applies."""
    if operation_code not in CONTROLLER_OPERATIONS:
        return False
    assignment = access.control_assignments.get(character_id)
    return (
        assignment is not None
        and CONTROLLER_MECHANICAL_STATE in CONTROL_ASSIGNMENT_CAPABILITIES[assignment.role]
        and not whole_character_denied(access, character_id)
        and not mechanical_state_denied(access, character_id)
    )


def may_discover_character(access: AccessContext, character_id: uuid.UUID) -> bool:
    """Whether the caller may already see the character: no whole-character deny, and a character-view tier or
    discovery. Reads the loaded context only."""
    return not whole_character_denied(access, character_id) and (
        holds_character_view_tier(access, character_id)
        or access.has_capability("character.discover", character_id=character_id)
    )


def controller_operation_refusal(
    access: AccessContext, character_id: uuid.UUID, operation_code: str
) -> BaseException | None:
    """The rule: `None` when it holds, otherwise the exact refusal (steps 1, 3 and 4)."""
    if whole_character_denied(access, character_id):
        return ControllerCharacterNotFoundError(f"character {character_id} is not visible")
    if controller_holds_operation(access, character_id, operation_code):
        return None
    if may_discover_character(access, character_id):
        return ControllerOperationDeniedError(
            f"{operation_code} on {character_id} is denied to {access.user_id}"
        )
    return ControllerCharacterNotFoundError(f"character {character_id} is not visible")


def controller_operations_for(access: AccessContext, character_id: uuid.UUID) -> list[str]:
    """The allow-listed codes the caller may use on the character, sorted: what the character read offers. The
    caller's own rights only; `[]` when none."""
    return sorted(
        code
        for code in CONTROLLER_OPERATIONS
        if controller_holds_operation(access, character_id, code)
    )
