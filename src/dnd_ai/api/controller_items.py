"""Controller equipment and attunement intents (P15-C20-S03-T02; plan §4.2.3; ADR 0021 §2.8).

    POST /campaigns/{campaign_id}/characters/{character_id}/controller/items/{item_instance_id}/equip
    POST /campaigns/{campaign_id}/characters/{character_id}/controller/items/{item_instance_id}/unequip
    POST /campaigns/{campaign_id}/characters/{character_id}/controller/items/{item_instance_id}/attune
    POST /campaigns/{campaign_id}/characters/{character_id}/controller/items/{item_instance_id}/end-attunement

The four named intents a player who controls the character uses on an item that character holds directly. This module
is deliberately separate from `dnd_ai.api.item_authoring`, whose canonical GM routes (`canon.edit`, the GM item view as
the response) are unchanged and never reached from here.

The route dependency is `campaign.view`; `canon.edit` confers nothing here. The controller-operation rule runs in a
pre-check dependency **before the idempotency lookup and before the body is validated**, so a caller who lost control
cannot replay a stored receipt and an unauthorized caller learns nothing from a schema error; `plan.finalize` judges it
again as the last statement on every path, a replay's included. OIDC only: a Foundry principal is refused.

The body is the item token the caller last read (`expected_last_event_id`, a required key, null when the campaign has no
state for the item yet), an optional session and an optional note. It names no character, holder, container, location,
ownership, quantity, world time or amount; unknown fields are 422. The response is a controller receipt (event, item,
new token, `is_equipped`, `is_attuned`), never the GM item view. One audit row per call, with the intent's name.
"""

import uuid
from collections.abc import Callable
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Connection

from dnd_ai.commands._controller_operations import require_may_operate
from dnd_ai.commands.controller_items import (
    ATTUNE_OPERATION,
    END_ATTUNEMENT_OPERATION,
    EQUIP_OPERATION,
    UNEQUIP_OPERATION,
    ControllerItemResult,
    controller_attune_item,
    controller_end_item_attunement,
    controller_equip_item,
    controller_unequip_item,
)
from dnd_ai.domain.access import AccessContext
from dnd_ai.domain.authorization import AuthorizationPlan
from dnd_ai.domain.controller_operations import (
    CONTROLLER_DETAILS_MAX_LENGTH,
    INTENT_ATTUNE_ITEM,
    INTENT_END_ITEM_ATTUNEMENT,
    INTENT_EQUIP_ITEM,
    INTENT_UNEQUIP_ITEM,
)

from ._authoring import start_campaign_idempotency
from .access import active_account_requirement, require_campaign_capability
from .audit import record_change_log
from .correlation import get_request_correlation_id
from .deps import get_connection, get_idempotency_key
from .idempotency import complete_idempotent_request
from .r01_route_plans import get_authorization_plan

router = APIRouter(tags=["controller-items"])

_BASE = "/campaigns/{campaign_id}/characters/{character_id}/controller/items/{item_instance_id}"

_view_access = require_campaign_capability("campaign.view")

_Conn = Annotated[Connection, Depends(get_connection)]
_Plan = Annotated[AuthorizationPlan, Depends(get_authorization_plan)]
_Key = Annotated[str | None, Depends(get_idempotency_key)]
_Corr = Annotated[str | None, Depends(get_request_correlation_id)]
_Access = Annotated[AccessContext, Depends(_view_access)]


class ControllerItemRequest(BaseModel):
    """The item token the caller last read (required key; null with no campaign state yet), an optional session and an
    optional note. Unknown fields are 422."""

    model_config = ConfigDict(extra="forbid")

    expected_last_event_id: uuid.UUID | None
    session_id: uuid.UUID | None = None
    note: str | None = Field(default=None, max_length=CONTROLLER_DETAILS_MAX_LENGTH)


class ControllerItemResponse(BaseModel):
    """The controller receipt: no GM-only field, no ownership, no other campaign's state."""

    event_id: uuid.UUID
    item_instance_id: uuid.UUID
    last_event_id: uuid.UUID
    is_equipped: bool
    is_attuned: bool


def _precheck(operation_code: str) -> Callable[..., None]:
    def precheck(character_id: uuid.UUID, access: _Access, connection: _Conn, plan: _Plan) -> None:
        """Before the idempotency lookup and the body: the caller's active account, then the rule (404 or 403
        `controller_operation_denied`)."""
        plan.require(connection, active_account_requirement())
        require_may_operate(
            connection,
            access=access,
            character_id=character_id,
            operation_code=operation_code,
            plan=plan,
        )

    return precheck


def _audit(
    connection: Connection,
    access: AccessContext,
    correlation_id: str | None,
    intent: str,
    result: ControllerItemResult,
) -> None:
    """Every successful item intent changes the item (a no-op is refused as `item_operation_invalid`): one audit row of
    the route campaign's item-state row, as the canonical operation records it, with the intent's name."""
    record_change_log(
        connection,
        change_action_code="updated",
        schema_name="campaign",
        table_name="campaign_item_state",
        record_id=result.item_instance_id,
        entity_id=result.item_instance_id,
        world_id=result.world_id,
        actor_user_id=access.user_id,
        correlation_id=correlation_id,
        command_name=intent,
        event_id=result.event_id,
        changed_fields=result.changed_fields or None,
    )


def _response(result: ControllerItemResult) -> ControllerItemResponse:
    return ControllerItemResponse(
        event_id=result.event_id,
        item_instance_id=result.item_instance_id,
        last_event_id=result.last_event_id,
        is_equipped=result.is_equipped,
        is_attuned=result.is_attuned,
    )


def _store_receipt(
    connection: Connection, reservation_id: uuid.UUID | None, response: BaseModel
) -> None:
    """The stored receipt is the response itself: ids and flags, never text."""
    if reservation_id is not None:
        complete_idempotent_request(
            connection,
            idempotent_request_id=reservation_id,
            response_status_code=200,
            response_body=response.model_dump(mode="json"),
        )


def _payload(
    character_id: uuid.UUID, item_instance_id: uuid.UUID, body: ControllerItemRequest
) -> dict[str, Any]:
    return {
        "character_id": str(character_id),
        "item_instance_id": str(item_instance_id),
        **body.model_dump(mode="json"),
    }


@router.post(_BASE + "/equip", response_model=ControllerItemResponse, status_code=200)
def controller_equip_item_endpoint(
    character_id: uuid.UUID,
    item_instance_id: uuid.UUID,
    body: ControllerItemRequest,
    access: _Access,
    _precheck_done: Annotated[None, Depends(_precheck(EQUIP_OPERATION))],
    plan: _Plan,
    connection: _Conn,
    idempotency_key: _Key,
    correlation_id: _Corr,
) -> Any:
    idem = start_campaign_idempotency(
        connection,
        actor_user_id=access.user_id,
        campaign_id=access.campaign_id,
        idempotency_key=idempotency_key,
        command_name=INTENT_EQUIP_ITEM,
        payload=_payload(character_id, item_instance_id, body),
        correlation_id=correlation_id,
        plan=plan,
    )
    if idem.replay is not None:
        return idem.replay
    result = controller_equip_item(
        connection,
        campaign_id=access.campaign_id,
        character_id=character_id,
        actor_user_id=access.user_id,
        item_instance_id=item_instance_id,
        expected_last_event_id=body.expected_last_event_id,
        session_id=body.session_id,
        note=body.note,
        plan=plan,
    )
    _audit(connection, access, correlation_id, INTENT_EQUIP_ITEM, result)
    response = _response(result)
    _store_receipt(connection, idem.reservation_id, response)
    plan.finalize(connection)  # R01: the last statement
    return response


@router.post(_BASE + "/unequip", response_model=ControllerItemResponse, status_code=200)
def controller_unequip_item_endpoint(
    character_id: uuid.UUID,
    item_instance_id: uuid.UUID,
    body: ControllerItemRequest,
    access: _Access,
    _precheck_done: Annotated[None, Depends(_precheck(UNEQUIP_OPERATION))],
    plan: _Plan,
    connection: _Conn,
    idempotency_key: _Key,
    correlation_id: _Corr,
) -> Any:
    idem = start_campaign_idempotency(
        connection,
        actor_user_id=access.user_id,
        campaign_id=access.campaign_id,
        idempotency_key=idempotency_key,
        command_name=INTENT_UNEQUIP_ITEM,
        payload=_payload(character_id, item_instance_id, body),
        correlation_id=correlation_id,
        plan=plan,
    )
    if idem.replay is not None:
        return idem.replay
    result = controller_unequip_item(
        connection,
        campaign_id=access.campaign_id,
        character_id=character_id,
        actor_user_id=access.user_id,
        item_instance_id=item_instance_id,
        expected_last_event_id=body.expected_last_event_id,
        session_id=body.session_id,
        note=body.note,
        plan=plan,
    )
    _audit(connection, access, correlation_id, INTENT_UNEQUIP_ITEM, result)
    response = _response(result)
    _store_receipt(connection, idem.reservation_id, response)
    plan.finalize(connection)  # R01: the last statement
    return response


@router.post(_BASE + "/attune", response_model=ControllerItemResponse, status_code=200)
def controller_attune_item_endpoint(
    character_id: uuid.UUID,
    item_instance_id: uuid.UUID,
    body: ControllerItemRequest,
    access: _Access,
    _precheck_done: Annotated[None, Depends(_precheck(ATTUNE_OPERATION))],
    plan: _Plan,
    connection: _Conn,
    idempotency_key: _Key,
    correlation_id: _Corr,
) -> Any:
    idem = start_campaign_idempotency(
        connection,
        actor_user_id=access.user_id,
        campaign_id=access.campaign_id,
        idempotency_key=idempotency_key,
        command_name=INTENT_ATTUNE_ITEM,
        payload=_payload(character_id, item_instance_id, body),
        correlation_id=correlation_id,
        plan=plan,
    )
    if idem.replay is not None:
        return idem.replay
    result = controller_attune_item(
        connection,
        campaign_id=access.campaign_id,
        character_id=character_id,
        actor_user_id=access.user_id,
        item_instance_id=item_instance_id,
        expected_last_event_id=body.expected_last_event_id,
        session_id=body.session_id,
        note=body.note,
        plan=plan,
    )
    _audit(connection, access, correlation_id, INTENT_ATTUNE_ITEM, result)
    response = _response(result)
    _store_receipt(connection, idem.reservation_id, response)
    plan.finalize(connection)  # R01: the last statement
    return response


@router.post(_BASE + "/end-attunement", response_model=ControllerItemResponse, status_code=200)
def controller_end_item_attunement_endpoint(
    character_id: uuid.UUID,
    item_instance_id: uuid.UUID,
    body: ControllerItemRequest,
    access: _Access,
    _precheck_done: Annotated[None, Depends(_precheck(END_ATTUNEMENT_OPERATION))],
    plan: _Plan,
    connection: _Conn,
    idempotency_key: _Key,
    correlation_id: _Corr,
) -> Any:
    idem = start_campaign_idempotency(
        connection,
        actor_user_id=access.user_id,
        campaign_id=access.campaign_id,
        idempotency_key=idempotency_key,
        command_name=INTENT_END_ITEM_ATTUNEMENT,
        payload=_payload(character_id, item_instance_id, body),
        correlation_id=correlation_id,
        plan=plan,
    )
    if idem.replay is not None:
        return idem.replay
    result = controller_end_item_attunement(
        connection,
        campaign_id=access.campaign_id,
        character_id=character_id,
        actor_user_id=access.user_id,
        item_instance_id=item_instance_id,
        expected_last_event_id=body.expected_last_event_id,
        session_id=body.session_id,
        note=body.note,
        plan=plan,
    )
    _audit(connection, access, correlation_id, INTENT_END_ITEM_ATTUNEMENT, result)
    response = _response(result)
    _store_receipt(connection, idem.reservation_id, response)
    plan.finalize(connection)  # R01: the last statement
    return response
