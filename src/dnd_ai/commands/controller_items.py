"""The controller equipment and attunement intents (P15-C20-S03-T02; plan §4.2.3; ADR 0021 §2.8, §3.1.1).

`controller_equip_item`, `controller_unequip_item`, `controller_attune_item` and `controller_end_item_attunement` are
the named intents a player who controls a character uses on an item that character holds directly in the route
campaign. Each runs, in this order and no other:

1. the controller-operation scope on the path character (`lock_controller_operation_scope`: the campaign actor prefix,
   the character `FOR SHARE`, the caller's assignment rows `FOR SHARE`, a fresh access context and the rule);
2. `validate_session_campaign`;
3. the request clock (`controller_operation_time`);
4. **the possession pre-check** (no lock): the item is a published item instance of the campaign's world and the route
   campaign's inventory entry names the path character as its holder. Anything else (another holder, a container, a
   location, unplaced, nonexistent, another world, unpublished) is the 404 of a nonexistent item (C20-R14, C20-R15);
5. attune only: the character's identification of the item on the campaign's timeline is `fully_identified`, otherwise
   `attunement_not_allowed`, the same refusal as an item that needs no attunement (C20-R13);
6. the **shared** implementation the canonical command uses (`_state_operation_impl`, `_attune_item_impl`,
   `_end_item_attunement_impl`) with `required_holder_id` = the path character, which repeats the holder check under the
   item locks before the token compare.

No canonical public wrapper, `lock_operation_scope`, `canon.edit`, ownership, transfer or award is reached from here.
Ownership and its token are never read or written. The response is a controller receipt, never the GM item view.
"""

import uuid
from dataclasses import dataclass

from sqlalchemy import Connection, text

from dnd_ai.domain.authoring import normalize_description
from dnd_ai.domain.authorization import AuthorizationPlan
from dnd_ai.domain.item_runtime import AttunementNotAllowedError

from ._content import EntityNotFoundError
from ._controller_operations import (
    ControllerOperationScope,
    controller_operation_time,
    lock_controller_operation_scope,
)
from ._shared import validate_session_campaign
from .item_operations import (
    ItemOperationResult,
    _attune_item_impl,
    _end_item_attunement_impl,
    _state_operation_impl,
)

#: The allow-listed operation each intent performs (the codes of `CONTROLLER_OPERATIONS`).
EQUIP_OPERATION = "equip_item"
UNEQUIP_OPERATION = "unequip_item"
ATTUNE_OPERATION = "attune_item"
END_ATTUNEMENT_OPERATION = "end_item_attunement"

_FULLY_IDENTIFIED = "fully_identified"

__all__ = [
    "ATTUNE_OPERATION",
    "END_ATTUNEMENT_OPERATION",
    "EQUIP_OPERATION",
    "UNEQUIP_OPERATION",
    "ControllerItemResult",
    "controller_attune_item",
    "controller_end_item_attunement",
    "controller_equip_item",
    "controller_unequip_item",
]


@dataclass(frozen=True)
class ControllerItemResult:
    """The controller receipt: the event, the item, its new mechanical token and the two flags the intent can change.
    `world_id` is for the audit row only and is not part of the response."""

    event_id: uuid.UUID
    item_instance_id: uuid.UUID
    world_id: uuid.UUID
    last_event_id: uuid.UUID
    is_equipped: bool
    is_attuned: bool
    changed_fields: dict[str, object]


def _require_held(
    connection: Connection,
    *,
    world_id: uuid.UUID,
    campaign_id: uuid.UUID,
    character_id: uuid.UUID,
    item_instance_id: uuid.UUID,
) -> None:
    """Step 4 (C20-R14, C20-R15): a published item instance of the world that the character holds directly in the route
    campaign. Every other case raises the exact error of a nonexistent item, before any item lock or other refusal."""
    found = connection.execute(
        text("""
            SELECT 1
            FROM campaign.campaign_inventory_entries ie
            JOIN core.entities e ON e.entity_id = ie.item_instance_id
            JOIN core.entity_types et ON et.entity_type_id = e.entity_type_id
            JOIN core.canon_statuses cs ON cs.canon_status_id = e.canon_status_id
            JOIN core.lifecycle_statuses ls ON ls.lifecycle_status_id = e.lifecycle_status_id
            WHERE ie.campaign_id = :campaign AND ie.item_instance_id = :item
              AND ie.holder_entity_id = :character
              AND e.world_id = :world AND et.code = 'item_instance'
              AND cs.code = 'canon' AND ls.code = 'active'
        """),
        {
            "campaign": campaign_id,
            "item": item_instance_id,
            "character": character_id,
            "world": world_id,
        },
    ).scalar()
    if found is None:
        raise EntityNotFoundError(f"item {item_instance_id} is not in this world")


def _require_fully_identified(
    connection: Connection,
    *,
    timeline_id: uuid.UUID,
    character_id: uuid.UUID,
    item_instance_id: uuid.UUID,
) -> None:
    """Step 5 (C20-R13): attunement is offered, and allowed, only once the character has fully identified the item on
    the campaign's timeline. Otherwise the same refusal as an item that needs no attunement, so the refusal does not
    reveal whether this one does."""
    level = connection.execute(
        text("""
            SELECT identification_level FROM knowledge.item_identification
            WHERE timeline_id = :timeline AND item_instance_id = :item AND knower_entity_id = :character
        """),
        {"timeline": timeline_id, "item": item_instance_id, "character": character_id},
    ).scalar()
    if level != _FULLY_IDENTIFIED:
        raise AttunementNotAllowedError(f"item {item_instance_id} cannot be attuned")


def _prepare(
    connection: Connection,
    *,
    campaign_id: uuid.UUID,
    character_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    item_instance_id: uuid.UUID,
    session_id: uuid.UUID | None,
    operation_code: str,
    plan: AuthorizationPlan,
) -> tuple[ControllerOperationScope, uuid.UUID]:
    """Steps 1 to 4, in order."""
    scope = lock_controller_operation_scope(
        connection,
        campaign_id=campaign_id,
        character_id=character_id,
        actor_user_id=actor_user_id,
        operation_code=operation_code,
        plan=plan,
    )
    validate_session_campaign(connection, campaign_id=campaign_id, session_id=session_id)
    time_id = controller_operation_time(connection, scope)
    _require_held(
        connection,
        world_id=scope.world_id,
        campaign_id=campaign_id,
        character_id=character_id,
        item_instance_id=item_instance_id,
    )
    return scope, time_id


def _receipt(
    connection: Connection,
    *,
    campaign_id: uuid.UUID,
    character_id: uuid.UUID,
    result: ItemOperationResult,
) -> ControllerItemResult:
    """The route campaign's rows after the write: the new token and the two flags (the character's own attunement)."""
    row = connection.execute(
        text("""
            SELECT s.last_event_id, s.is_equipped,
                   EXISTS (
                       SELECT 1 FROM campaign.campaign_item_attunements a
                       WHERE a.campaign_id = s.campaign_id AND a.item_instance_id = s.item_instance_id
                         AND a.character_id = :character AND a.broken_world_time_id IS NULL
                   ) AS is_attuned
            FROM campaign.campaign_item_state s
            WHERE s.campaign_id = :campaign AND s.item_instance_id = :item
        """),
        {"campaign": campaign_id, "item": result.item_instance_id, "character": character_id},
    ).one()
    return ControllerItemResult(
        event_id=result.event_id,
        item_instance_id=result.item_instance_id,
        world_id=result.world_id,
        last_event_id=row.last_event_id,
        is_equipped=bool(row.is_equipped),
        is_attuned=bool(row.is_attuned),
        changed_fields=dict(result.changed_fields),
    )


def _state_intent(
    connection: Connection,
    *,
    operation: str,
    operation_code: str,
    campaign_id: uuid.UUID,
    character_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    item_instance_id: uuid.UUID,
    expected_last_event_id: uuid.UUID | None,
    session_id: uuid.UUID | None,
    note: str | None,
    plan: AuthorizationPlan,
) -> ControllerItemResult:
    details = normalize_description(note)
    scope, time_id = _prepare(
        connection,
        campaign_id=campaign_id,
        character_id=character_id,
        actor_user_id=actor_user_id,
        item_instance_id=item_instance_id,
        session_id=session_id,
        operation_code=operation_code,
        plan=plan,
    )
    result = _state_operation_impl(
        connection,
        operation=operation,
        world_id=scope.world_id,
        timeline_id=scope.timeline_id,
        campaign_id=campaign_id,
        actor_user_id=actor_user_id,
        item_instance_id=item_instance_id,
        expected_last_event_id=expected_last_event_id,
        time_id=time_id,
        session_id=session_id,
        details=details,
        required_holder_id=character_id,
    )
    return _receipt(connection, campaign_id=campaign_id, character_id=character_id, result=result)


def controller_equip_item(
    connection: Connection,
    *,
    campaign_id: uuid.UUID,
    character_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    item_instance_id: uuid.UUID,
    expected_last_event_id: uuid.UUID | None,
    session_id: uuid.UUID | None,
    note: str | None,
    plan: AuthorizationPlan,
) -> ControllerItemResult:
    """Equip an item the character holds directly; the canonical preconditions apply once possession is established."""
    return _state_intent(
        connection,
        operation="equip",
        operation_code=EQUIP_OPERATION,
        campaign_id=campaign_id,
        character_id=character_id,
        actor_user_id=actor_user_id,
        item_instance_id=item_instance_id,
        expected_last_event_id=expected_last_event_id,
        session_id=session_id,
        note=note,
        plan=plan,
    )


def controller_unequip_item(
    connection: Connection,
    *,
    campaign_id: uuid.UUID,
    character_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    item_instance_id: uuid.UUID,
    expected_last_event_id: uuid.UUID | None,
    session_id: uuid.UUID | None,
    note: str | None,
    plan: AuthorizationPlan,
) -> ControllerItemResult:
    """Unequip an item the character holds directly."""
    return _state_intent(
        connection,
        operation="unequip",
        operation_code=UNEQUIP_OPERATION,
        campaign_id=campaign_id,
        character_id=character_id,
        actor_user_id=actor_user_id,
        item_instance_id=item_instance_id,
        expected_last_event_id=expected_last_event_id,
        session_id=session_id,
        note=note,
        plan=plan,
    )


def controller_attune_item(
    connection: Connection,
    *,
    campaign_id: uuid.UUID,
    character_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    item_instance_id: uuid.UUID,
    expected_last_event_id: uuid.UUID | None,
    session_id: uuid.UUID | None,
    note: str | None,
    plan: AuthorizationPlan,
) -> ControllerItemResult:
    """Attune the path character to an item it holds directly and has fully identified: then the shared implementation's
    ED-12 check, advisory lock, three-item limit and remaining preconditions."""
    details = normalize_description(note)
    scope, time_id = _prepare(
        connection,
        campaign_id=campaign_id,
        character_id=character_id,
        actor_user_id=actor_user_id,
        item_instance_id=item_instance_id,
        session_id=session_id,
        operation_code=ATTUNE_OPERATION,
        plan=plan,
    )
    _require_fully_identified(
        connection,
        timeline_id=scope.timeline_id,
        character_id=character_id,
        item_instance_id=item_instance_id,
    )
    result = _attune_item_impl(
        connection,
        world_id=scope.world_id,
        timeline_id=scope.timeline_id,
        campaign_id=campaign_id,
        actor_user_id=actor_user_id,
        item_instance_id=item_instance_id,
        character_id=character_id,
        expected_last_event_id=expected_last_event_id,
        time_id=time_id,
        session_id=session_id,
        details=details,
        required_holder_id=character_id,
    )
    return _receipt(connection, campaign_id=campaign_id, character_id=character_id, result=result)


def controller_end_item_attunement(
    connection: Connection,
    *,
    campaign_id: uuid.UUID,
    character_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    item_instance_id: uuid.UUID,
    expected_last_event_id: uuid.UUID | None,
    session_id: uuid.UUID | None,
    note: str | None,
    plan: AuthorizationPlan,
) -> ControllerItemResult:
    """End the path character's own open attunement to an item it holds directly, at the campaign clock (which must be
    after the attunement began)."""
    details = normalize_description(note)
    scope, time_id = _prepare(
        connection,
        campaign_id=campaign_id,
        character_id=character_id,
        actor_user_id=actor_user_id,
        item_instance_id=item_instance_id,
        session_id=session_id,
        operation_code=END_ATTUNEMENT_OPERATION,
        plan=plan,
    )
    result = _end_item_attunement_impl(
        connection,
        world_id=scope.world_id,
        timeline_id=scope.timeline_id,
        campaign_id=campaign_id,
        actor_user_id=actor_user_id,
        item_instance_id=item_instance_id,
        expected_last_event_id=expected_last_event_id,
        time_id=time_id,
        session_id=session_id,
        details=details,
        required_holder_id=character_id,
        required_attuned_character_id=character_id,
    )
    return _receipt(connection, campaign_id=campaign_id, character_id=character_id, result=result)
