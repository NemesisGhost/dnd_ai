"""The campaign's self-manageable condition designations (P15-C20-S02-T02; plan §4.1.3, C20-R11; ADR 0021 §2.5a).

    GET  /campaigns/{campaign_id}/self-manageable-conditions                      campaign.view
    POST /campaigns/{campaign_id}/self-manageable-conditions                      canon.edit (OIDC only)
    POST /campaigns/{campaign_id}/self-manageable-conditions/{condition_id}/end   canon.edit (OIDC only)

A campaign's GM (campaign `canon.edit`, OD-10) designates the conditions a player who controls a character may apply
and remove. The list is readable by every campaign member: the designation is a campaign rule its players follow, and
it names only rules reference data. The two writes accept `Idempotency-Key`, write one audit row per change and no
event (a campaign rule is not world state). A Foundry principal is refused.
"""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy import Connection

from dnd_ai.commands.self_manageable_conditions import (
    SelfManageableConditionResult,
    designate_self_manageable_condition,
    end_self_manageable_condition_designation,
)
from dnd_ai.domain.access import AccessContext
from dnd_ai.domain.authorization import AuthorizationPlan
from dnd_ai.queries.self_manageable_conditions import list_self_manageable_conditions

from ._authoring import start_campaign_idempotency
from .access import require_campaign_capability
from .audit import record_change_log
from .correlation import get_request_correlation_id
from .deps import get_connection, get_idempotency_key
from .idempotency import complete_idempotent_request
from .r01_route_plans import get_authorization_plan

router = APIRouter(tags=["self-manageable-conditions"])

_BASE = "/campaigns/{campaign_id}/self-manageable-conditions"
INTENT_DESIGNATE = "designate_self_manageable_condition"
INTENT_END = "end_self_manageable_condition_designation"

_Conn = Annotated[Connection, Depends(get_connection)]
_Plan = Annotated[AuthorizationPlan, Depends(get_authorization_plan)]
_Key = Annotated[str | None, Depends(get_idempotency_key)]
_Corr = Annotated[str | None, Depends(get_request_correlation_id)]
_Reader = Annotated[AccessContext, Depends(require_campaign_capability("campaign.view"))]
_Editor = Annotated[AccessContext, Depends(require_campaign_capability("canon.edit"))]


class DesignateSelfManageableConditionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    condition_id: uuid.UUID


class EndSelfManageableConditionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SelfManageableConditionResponse(BaseModel):
    condition_id: uuid.UUID
    changed: bool


class SelfManageableConditionEntry(BaseModel):
    condition_id: uuid.UUID
    code: str
    name: str


@router.get(_BASE, response_model=list[SelfManageableConditionEntry])
def list_self_manageable_conditions_endpoint(
    access: _Reader, connection: _Conn
) -> list[SelfManageableConditionEntry]:
    return [
        SelfManageableConditionEntry(condition_id=v.condition_id, code=v.code, name=v.name)
        for v in list_self_manageable_conditions(connection, campaign_id=access.campaign_id)
    ]


def _store_receipt(
    connection: Connection, reservation_id: uuid.UUID | None, response: BaseModel
) -> None:
    """The stored receipt is the response itself: a rules condition id and a flag, never text."""
    if reservation_id is not None:
        complete_idempotent_request(
            connection,
            idempotent_request_id=reservation_id,
            response_status_code=200,
            response_body=response.model_dump(mode="json"),
        )


def _audit(
    connection: Connection,
    access: AccessContext,
    result: SelfManageableConditionResult,
    correlation_id: str | None,
    command_name: str,
    action: str,
) -> None:
    record_change_log(
        connection,
        change_action_code=action,
        schema_name="campaign",
        table_name="campaign_self_manageable_conditions",
        record_id=result.record_id,
        entity_id=None,
        world_id=result.world_id,
        actor_user_id=access.user_id,
        correlation_id=correlation_id,
        command_name=command_name,
        event_id=None,
    )


@router.post(_BASE, response_model=SelfManageableConditionResponse, status_code=200)
def designate_self_manageable_condition_endpoint(
    body: DesignateSelfManageableConditionRequest,
    access: _Editor,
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
        command_name=INTENT_DESIGNATE,
        payload=body.model_dump(mode="json"),
        correlation_id=correlation_id,
        plan=plan,
    )
    if idem.replay is not None:
        return idem.replay
    result = designate_self_manageable_condition(
        connection,
        campaign_id=access.campaign_id,
        actor_user_id=access.user_id,
        condition_id=body.condition_id,
        plan=plan,
    )
    if result.changed:
        _audit(connection, access, result, correlation_id, INTENT_DESIGNATE, "created")
    response = SelfManageableConditionResponse(
        condition_id=result.condition_id, changed=result.changed
    )
    _store_receipt(connection, idem.reservation_id, response)
    plan.finalize(connection)  # R01: the last statement
    return response


@router.post(_BASE + "/{condition_id}/end", response_model=SelfManageableConditionResponse)
def end_self_manageable_condition_designation_endpoint(
    condition_id: uuid.UUID,
    body: EndSelfManageableConditionRequest,
    access: _Editor,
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
        command_name=INTENT_END,
        payload={"condition_id": str(condition_id), **body.model_dump(mode="json")},
        correlation_id=correlation_id,
        plan=plan,
    )
    if idem.replay is not None:
        return idem.replay
    result = end_self_manageable_condition_designation(
        connection,
        campaign_id=access.campaign_id,
        actor_user_id=access.user_id,
        condition_id=condition_id,
        plan=plan,
    )
    if result.changed:
        _audit(connection, access, result, correlation_id, INTENT_END, "updated")
    response = SelfManageableConditionResponse(
        condition_id=result.condition_id, changed=result.changed
    )
    _store_receipt(connection, idem.reservation_id, response)
    plan.finalize(connection)  # R01: the last statement
    return response
