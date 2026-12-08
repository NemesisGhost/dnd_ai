"""Item instance and item runtime policy (Phase 15 checkpoint 15.3B-1b).

An item instance is a particular object in the world (a named sword, one healing potion in a
chest). Authoring it writes a lifecycle-managed definition row; where it is, who carries it, its
condition, charges, equipped and destroyed state and any attunement (all the route campaign's own
state), and who owns it (shared timeline state) are changed only by the operations here, one causal
event each.

`campaign_item_state.last_event_id` (the route campaign's row) is the item's optimistic token for its
mechanical state ("last event seen"): every operation except an ownership change writes it, so a caller
that read the item before another operation of the same campaign ran is stale whichever of that
campaign's tables the operation touched. Another campaign's operations never make it stale. Shared ownership has its own
token, `item_ownership.last_event_id` (ADR 0021 section 3.1.1, R19-11), checked only by an operation
that assigns or changes the owner. Award and transfer take an explicit ownership intent (R19-12).
"""

from typing import Literal

from .authoring import AuthoringValidationError, StaleWriteError
from .errors import SafeMessageError

ORIGIN_NOTES_MAX_LENGTH = 4000
QUANTITY_MAX = 9999
MAX_ATTUNEMENTS_PER_CHARACTER = 3
HOLDER_TYPE_CODES = frozenset({"npc", "player_character", "character"})
#: Who may own an item: a character or an organization of the world (today's holder rule extended to
#: organizations, plan section 3.4).
OWNER_TYPE_CODES = HOLDER_TYPE_CODES | frozenset(
    {
        "organization",
        "business",
        "government",
        "religious_organization",
        "military_unit",
        "political_faction",
    }
)

#: What award and transfer do to the shared owner. There is no default (R19-12, T51).
OwnershipIntent = Literal["unchanged", "assign_to_holder"]
OWNERSHIP_INTENTS: tuple[str, ...] = ("unchanged", "assign_to_holder")

# operation name -> (event type recorded, event display name)
OPERATION_EVENTS: dict[str, tuple[str, str]] = {
    "award": ("item_acquired", "Item awarded"),
    "transfer": ("item_transferred", "Item transferred"),
    "equip": ("item_equipped", "Item equipped"),
    "unequip": ("item_unequipped", "Item unequipped"),
    "consume": ("item_consumed", "Item consumed"),
    "damage": ("item_damaged", "Item damaged"),
    "repair": ("item_repaired", "Item repaired"),
    "destroy": ("item_destroyed", "Item destroyed"),
    "attune": ("item_attuned", "Item attuned"),
    "end_attunement": ("item_attunement_ended", "Item attunement ended"),
    "change_ownership": ("item_ownership_changed", "Item ownership changed"),
}


def normalize_origin_notes(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None
    clean = value.strip()
    if len(clean) > ORIGIN_NOTES_MAX_LENGTH:
        raise AuthoringValidationError(
            f"origin_notes must be at most {ORIGIN_NOTES_MAX_LENGTH} characters"
        )
    return clean


def normalize_quantity(value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= QUANTITY_MAX:
        raise AuthoringValidationError(f"quantity must be between 1 and {QUANTITY_MAX}")
    return value


def normalize_percentage_amount(value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 100:
        raise AuthoringValidationError("amount must be a whole number from 1 to 100")
    return value


class OwnershipIntentRequiredError(SafeMessageError):
    """Award or transfer without an explicit `ownership` intent (R19-12). Nothing is written."""

    safe_status_code = 422
    safe_error_code = "ownership_intent_required"
    safe_message = "Say whether this changes who owns the item: unchanged or assign_to_holder."


class OwnershipTokenRequiredError(SafeMessageError):
    """An operation that assigns the owner without `expected_ownership_event_id` (R19-11)."""

    safe_status_code = 422
    safe_error_code = "ownership_token_required"
    safe_message = "Assigning ownership needs the ownership revision you last saw."


class OwnershipHolderRequiredError(SafeMessageError):
    """`assign_to_holder` needs a character holder; a container or place cannot own an item."""

    safe_status_code = 422
    safe_error_code = "validation_failed"
    safe_message = "Assigning ownership needs a character to receive the item."


class StaleCampaignItemError(StaleWriteError):
    """The item's mechanical-state token is stale. `detail.side` says which check failed."""

    safe_detail = {"side": "campaign_item"}


class StaleOwnershipError(StaleWriteError):
    """The shared ownership token is stale. No other campaign's values are disclosed."""

    safe_detail = {"side": "ownership"}


class ItemDefinitionVersionMismatchError(SafeMessageError):
    """Attuning an item whose definition belongs to another ruleset version than the campaign's pin (ED-12).

    The message names no other campaign and no version."""

    safe_status_code = 400
    safe_error_code = "item_definition_version_mismatch"
    safe_message = (
        "This item's definition belongs to a different ruleset version than this campaign uses."
    )


class ItemDefinitionInvalidError(SafeMessageError):
    """The definition is not a published one this world can use."""

    safe_status_code = 400
    safe_error_code = "item_definition_invalid"
    safe_message = "Choose a published item definition available to this world."


class ItemHolderInvalidError(SafeMessageError):
    """The holder, container or place is not a published thing of this world."""

    safe_status_code = 400
    safe_error_code = "item_destination_invalid"
    safe_message = "Choose a published character, container item or place in this world."


class ItemContainerInvalidError(SafeMessageError):
    """The container is not a container, or placing the item in it would form a loop."""

    safe_status_code = 400
    safe_error_code = "item_container_invalid"
    safe_message = "That item cannot be placed in that container."


class ItemDestroyedError(SafeMessageError):
    safe_status_code = 409
    safe_error_code = "item_destroyed"
    safe_message = "This item is destroyed."


class ItemAlreadyPlacedError(SafeMessageError):
    safe_status_code = 409
    safe_error_code = "item_already_placed"
    safe_message = "This item already has a place; transfer it instead."


class ItemNotHeldError(SafeMessageError):
    safe_status_code = 409
    safe_error_code = "item_not_held"
    safe_message = "This item must be carried by a character for that."


class ItemEquippedError(SafeMessageError):
    safe_status_code = 409
    safe_error_code = "item_equipped"
    safe_message = "Unequip this item first."


class ItemAttunedError(SafeMessageError):
    safe_status_code = 409
    safe_error_code = "item_attuned"
    safe_message = "End this item's attunement first."


class ItemOperationInvalidError(SafeMessageError):
    safe_status_code = 409
    safe_error_code = "item_operation_invalid"
    safe_message = "That cannot be done to this item as it is now."


class AttunementNotAllowedError(SafeMessageError):
    safe_status_code = 409
    safe_error_code = "attunement_not_allowed"
    safe_message = "This item cannot be attuned right now."
