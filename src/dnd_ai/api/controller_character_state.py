"""Controller hit-point intents (P15-C20-S01-T02; plan §3.3, §3.7, §3.8; ADR 0021 §2.8).

    POST /campaigns/{campaign_id}/characters/{character_id}/controller/hit-points
    POST /campaigns/{campaign_id}/characters/{character_id}/controller/temporary-hit-points
    POST /campaigns/{campaign_id}/characters/{character_id}/controller/resources
    POST /campaigns/{campaign_id}/characters/{character_id}/controller/conditions
    POST /campaigns/{campaign_id}/characters/{character_id}/controller/conditions/{condition_id}/remove

The two named intents a player who controls the character uses. This module is deliberately separate from
`dnd_ai.api.character_state`, whose canonical GM handlers (`canon.edit`, Foundry scope on `hit-points`) are unchanged
and are never reached from here.

The route dependency is `campaign.view`, not `canon.edit`: the controller need not hold it, and `canon.edit` confers
nothing on these routes. The controller-operation rule runs in a pre-check dependency **before the idempotency lookup
and before the body is validated**, so a caller who lost control cannot replay a stored receipt and an unauthorized
caller learns nothing from a schema error. The same decision is registered as a requirement of the request's
`AuthorizationPlan` and judged again, with the caller's active account, by `plan.finalize`, the last statement on every
path (a replay's included). The command re-judges under its own locks (`lock_controller_operation_scope`).

Neither body carries a world time, a maximum or any character other than the path's: the event is recorded at the
campaign's effective clock. Unknown fields are 422. OIDC only: a Foundry principal is refused (plan R6). One audit row
is written per call that changed something, with the intent's name and no Foundry fields. The stored receipt is the
response itself (event id, values and a flag, no text).
"""

import uuid
from collections.abc import Callable
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Connection

from dnd_ai.commands._controller_operations import require_may_operate
from dnd_ai.commands.character_state import MAX_TEMPORARY_HIT_POINTS
from dnd_ai.commands.controller_character_state import (
    ADJUST_OPERATION,
    ADJUST_RESOURCE_OPERATION,
    APPLY_CONDITION_OPERATION,
    REMOVE_CONDITION_OPERATION,
    SET_TEMPORARY_OPERATION,
    controller_adjust_character_resource,
    controller_adjust_hit_points,
    controller_apply_character_condition,
    controller_remove_character_condition,
    controller_set_temporary_hit_points,
)
from dnd_ai.domain.access import AccessContext
from dnd_ai.domain.authorization import AuthorizationPlan
from dnd_ai.domain.controller_operations import (
    CONTROLLER_DETAILS_MAX_LENGTH,
    INTENT_ADJUST_CHARACTER_RESOURCE,
    INTENT_ADJUST_HIT_POINTS,
    INTENT_APPLY_CHARACTER_CONDITION,
    INTENT_REMOVE_CHARACTER_CONDITION,
    INTENT_SET_TEMPORARY_HIT_POINTS,
)

from ._authoring import start_campaign_idempotency
from ._shared import timeline_world_id
from .access import active_account_requirement, require_campaign_capability
from .audit import record_change_log
from .character_state import (
    AdjustCharacterResourceResponse,
    AdjustHitPointsResponse,
    ApplyCharacterConditionResponse,
    RemoveCharacterConditionResponse,
    SetTemporaryHitPointsResponse,
)
from .correlation import get_request_correlation_id
from .deps import get_connection, get_idempotency_key
from .idempotency import complete_idempotent_request
from .r01_route_plans import get_authorization_plan

router = APIRouter(tags=["controller-character-state"])

_BASE = "/campaigns/{campaign_id}/characters/{character_id}/controller"

_view_access = require_campaign_capability("campaign.view")

_Conn = Annotated[Connection, Depends(get_connection)]
_Plan = Annotated[AuthorizationPlan, Depends(get_authorization_plan)]
_Key = Annotated[str | None, Depends(get_idempotency_key)]
_Corr = Annotated[str | None, Depends(get_request_correlation_id)]
_Access = Annotated[AccessContext, Depends(_view_access)]

#: The bound of a signed delta (plan §3.3, `MAX_HIT_POINTS`); the same number as the temporary-hit-points bound.
MAX_HIT_POINTS = MAX_TEMPORARY_HIT_POINTS


class ControllerAdjustHitPointsRequest(BaseModel):
    """A signed delta and nothing else: no world time, no maximum, no other character. Unknown fields are 422."""

    model_config = ConfigDict(extra="forbid")

    delta: int = Field(ge=-MAX_HIT_POINTS, le=MAX_HIT_POINTS)
    session_id: uuid.UUID | None = None
    details: str | None = Field(default=None, max_length=CONTROLLER_DETAILS_MAX_LENGTH)


class ControllerSetTemporaryHitPointsRequest(BaseModel):
    """An exact value with the value the caller last read (required). Unknown fields are 422."""

    model_config = ConfigDict(extra="forbid")

    temporary_hit_points: int = Field(ge=0, le=MAX_TEMPORARY_HIT_POINTS)
    expected_temporary_hit_points: int = Field(ge=0, le=MAX_TEMPORARY_HIT_POINTS)
    session_id: uuid.UUID | None = None
    details: str | None = Field(default=None, max_length=CONTROLLER_DETAILS_MAX_LENGTH)


class ControllerAdjustCharacterResourceRequest(BaseModel):
    """A resource definition and a signed delta: no world time, no maximum, no other character. Unknown fields are
    422. A zero delta is a valid no-op."""

    model_config = ConfigDict(extra="forbid")

    resource_definition_id: uuid.UUID
    delta: int = Field(ge=-MAX_HIT_POINTS, le=MAX_HIT_POINTS)
    session_id: uuid.UUID | None = None
    details: str | None = Field(default=None, max_length=CONTROLLER_DETAILS_MAX_LENGTH)


class ControllerApplyCharacterConditionRequest(BaseModel):
    """A designated condition and an optional note: no world time, no other character. Unknown fields are 422."""

    model_config = ConfigDict(extra="forbid")

    condition_id: uuid.UUID
    source_description: str | None = Field(default=None, max_length=CONTROLLER_DETAILS_MAX_LENGTH)
    session_id: uuid.UUID | None = None
    details: str | None = Field(default=None, max_length=CONTROLLER_DETAILS_MAX_LENGTH)


class ControllerRemoveCharacterConditionRequest(BaseModel):
    """Nothing but an optional session and note: the condition is in the path. Unknown fields are 422."""

    model_config = ConfigDict(extra="forbid")

    session_id: uuid.UUID | None = None
    details: str | None = Field(default=None, max_length=CONTROLLER_DETAILS_MAX_LENGTH)


def _precheck(operation_code: str) -> Callable[..., None]:
    def precheck(character_id: uuid.UUID, access: _Access, connection: _Conn, plan: _Plan) -> None:
        """Before the idempotency lookup and the body: the caller's active account (judged again by the final check,
        a keyed replay's included), then the rule (404 or 403 `controller_operation_denied`)."""
        plan.require(connection, active_account_requirement())
        require_may_operate(
            connection,
            access=access,
            character_id=character_id,
            operation_code=operation_code,
            plan=plan,
        )

    return precheck


def _store_receipt(
    connection: Connection, reservation_id: uuid.UUID | None, response: BaseModel
) -> None:
    """The stored receipt is the response itself: ids, numbers and a flag, never text."""
    if reservation_id is not None:
        complete_idempotent_request(
            connection,
            idempotent_request_id=reservation_id,
            response_status_code=200,
            response_body=response.model_dump(mode="json"),
        )


@router.post(_BASE + "/hit-points", response_model=AdjustHitPointsResponse, status_code=200)
def controller_adjust_hit_points_endpoint(
    character_id: uuid.UUID,
    body: ControllerAdjustHitPointsRequest,
    access: _Access,
    _precheck_done: Annotated[None, Depends(_precheck(ADJUST_OPERATION))],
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
        command_name=INTENT_ADJUST_HIT_POINTS,
        payload={"character_id": str(character_id), **body.model_dump(mode="json")},
        correlation_id=correlation_id,
        plan=plan,
    )
    if idem.replay is not None:
        return idem.replay
    result = controller_adjust_hit_points(
        connection,
        campaign_id=access.campaign_id,
        character_id=character_id,
        actor_user_id=access.user_id,
        delta=body.delta,
        session_id=body.session_id,
        details=body.details,
        plan=plan,
    )
    if result.changed:
        _audit(
            connection,
            access,
            character_id,
            correlation_id,
            INTENT_ADJUST_HIT_POINTS,
            result.event_id,
        )
    response = AdjustHitPointsResponse(
        event_id=result.event_id,
        previous_hit_points=result.previous_hit_points,
        new_hit_points=result.new_hit_points,
        changed=result.changed,
    )
    _store_receipt(connection, idem.reservation_id, response)
    plan.finalize(connection)  # R01: the last statement
    return response


@router.post(
    _BASE + "/temporary-hit-points", response_model=SetTemporaryHitPointsResponse, status_code=200
)
def controller_set_temporary_hit_points_endpoint(
    character_id: uuid.UUID,
    body: ControllerSetTemporaryHitPointsRequest,
    access: _Access,
    _precheck_done: Annotated[None, Depends(_precheck(SET_TEMPORARY_OPERATION))],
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
        command_name=INTENT_SET_TEMPORARY_HIT_POINTS,
        payload={"character_id": str(character_id), **body.model_dump(mode="json")},
        correlation_id=correlation_id,
        plan=plan,
    )
    if idem.replay is not None:
        return idem.replay
    result = controller_set_temporary_hit_points(
        connection,
        campaign_id=access.campaign_id,
        character_id=character_id,
        actor_user_id=access.user_id,
        temporary_hit_points=body.temporary_hit_points,
        expected_temporary_hit_points=body.expected_temporary_hit_points,
        session_id=body.session_id,
        details=body.details,
        plan=plan,
    )
    if result.changed:
        _audit(
            connection,
            access,
            character_id,
            correlation_id,
            INTENT_SET_TEMPORARY_HIT_POINTS,
            result.event_id,
        )
    response = SetTemporaryHitPointsResponse(
        event_id=result.event_id,
        previous_temporary_hit_points=result.previous_temporary_hit_points,
        new_temporary_hit_points=result.new_temporary_hit_points,
        changed=result.changed,
    )
    _store_receipt(connection, idem.reservation_id, response)
    plan.finalize(connection)  # R01: the last statement
    return response


@router.post(_BASE + "/resources", response_model=AdjustCharacterResourceResponse, status_code=200)
def controller_adjust_character_resource_endpoint(
    character_id: uuid.UUID,
    body: ControllerAdjustCharacterResourceRequest,
    access: _Access,
    _precheck_done: Annotated[None, Depends(_precheck(ADJUST_RESOURCE_OPERATION))],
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
        command_name=INTENT_ADJUST_CHARACTER_RESOURCE,
        payload={"character_id": str(character_id), **body.model_dump(mode="json")},
        correlation_id=correlation_id,
        plan=plan,
    )
    if idem.replay is not None:
        return idem.replay
    result = controller_adjust_character_resource(
        connection,
        campaign_id=access.campaign_id,
        character_id=character_id,
        actor_user_id=access.user_id,
        resource_definition_id=body.resource_definition_id,
        delta=body.delta,
        session_id=body.session_id,
        details=body.details,
        plan=plan,
    )
    if result.changed:
        _audit(
            connection,
            access,
            character_id,
            correlation_id,
            INTENT_ADJUST_CHARACTER_RESOURCE,
            result.event_id,
            table_name="campaign_character_resources",
        )
    response = AdjustCharacterResourceResponse(
        event_id=result.event_id,
        previous_amount=result.previous_amount,
        new_amount=result.new_amount,
        changed=result.changed,
    )
    _store_receipt(connection, idem.reservation_id, response)
    plan.finalize(connection)  # R01: the last statement
    return response


@router.post(_BASE + "/conditions", response_model=ApplyCharacterConditionResponse, status_code=200)
def controller_apply_character_condition_endpoint(
    character_id: uuid.UUID,
    body: ControllerApplyCharacterConditionRequest,
    access: _Access,
    _precheck_done: Annotated[None, Depends(_precheck(APPLY_CONDITION_OPERATION))],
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
        command_name=INTENT_APPLY_CHARACTER_CONDITION,
        payload={"character_id": str(character_id), **body.model_dump(mode="json")},
        correlation_id=correlation_id,
        plan=plan,
    )
    if idem.replay is not None:
        return idem.replay
    result = controller_apply_character_condition(
        connection,
        campaign_id=access.campaign_id,
        character_id=character_id,
        actor_user_id=access.user_id,
        condition_id=body.condition_id,
        source_description=body.source_description,
        session_id=body.session_id,
        details=body.details,
        plan=plan,
    )
    if result.changed:
        _audit(
            connection,
            access,
            character_id,
            correlation_id,
            INTENT_APPLY_CHARACTER_CONDITION,
            result.event_id,
            table_name="campaign_character_conditions",
            action="created",
        )
    response = ApplyCharacterConditionResponse(event_id=result.event_id, changed=result.changed)
    _store_receipt(connection, idem.reservation_id, response)
    plan.finalize(connection)  # R01: the last statement
    return response


@router.post(
    _BASE + "/conditions/{condition_id}/remove",
    response_model=RemoveCharacterConditionResponse,
    status_code=200,
)
def controller_remove_character_condition_endpoint(
    character_id: uuid.UUID,
    condition_id: uuid.UUID,
    body: ControllerRemoveCharacterConditionRequest,
    access: _Access,
    _precheck_done: Annotated[None, Depends(_precheck(REMOVE_CONDITION_OPERATION))],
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
        command_name=INTENT_REMOVE_CHARACTER_CONDITION,
        payload={
            "character_id": str(character_id),
            "condition_id": str(condition_id),
            **body.model_dump(mode="json"),
        },
        correlation_id=correlation_id,
        plan=plan,
    )
    if idem.replay is not None:
        return idem.replay
    result = controller_remove_character_condition(
        connection,
        campaign_id=access.campaign_id,
        character_id=character_id,
        actor_user_id=access.user_id,
        condition_id=condition_id,
        session_id=body.session_id,
        details=body.details,
        plan=plan,
    )
    if result.changed:
        _audit(
            connection,
            access,
            character_id,
            correlation_id,
            INTENT_REMOVE_CHARACTER_CONDITION,
            result.event_id,
            table_name="campaign_character_conditions",
            action="deleted",
        )
    response = RemoveCharacterConditionResponse(event_id=result.event_id, changed=result.changed)
    _store_receipt(connection, idem.reservation_id, response)
    plan.finalize(connection)  # R01: the last statement
    return response


def _audit(
    connection: Connection,
    access: AccessContext,
    character_id: uuid.UUID,
    correlation_id: str | None,
    command_name: str,
    event_id: uuid.UUID | None,
    table_name: str = "campaign_character_state",
    action: str = "updated",
) -> None:
    record_change_log(
        connection,
        change_action_code=action,
        schema_name="campaign",
        table_name=table_name,
        record_id=None,
        entity_id=character_id,
        world_id=timeline_world_id(connection, access.timeline_id),
        actor_user_id=access.user_id,
        correlation_id=correlation_id,
        command_name=command_name,
        event_id=event_id,
    )
