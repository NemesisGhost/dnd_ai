"""Player-character authoring delegations (P15-C13-S02-T02; ADR 0021 §4.2-§4.3, OD-C13-8).

    GET  /campaigns/{campaign_id}/characters/{character_id}/authoring-delegations
    POST /campaigns/{campaign_id}/characters/{character_id}/authoring-delegations
    POST /campaigns/{campaign_id}/characters/{character_id}/authoring-delegations/{character_authoring_delegation_id}/revoke

Every route requires campaign `canon.edit` on the route campaign, checked by the dependency before the character is
resolved; Foundry principals are refused. Granting and revoking also need `world.canon.review` on the campaign's
world, and a grant needs each operation's matching world capability (`world.canon.edit` for `identity_edit`,
`lifecycle_submit` and `build_create_campaign_scoped`). The delegated campaign is the route campaign. Player
characters only. The operation codes are closed.

R01: keyed-optional **post-write** authoring-scope plans. The handler registers every decision the command will
register (campaign `canon.edit`, `world.canon.review`, then `world.canon.edit` when needed) **before** the idempotency
start, so a replay is judged against the same requirements; the final check is the handler's last statement. A keyed
request stores the minimal campaign receipt (ids, flags and validated operation codes). One audit row per written row
(`created` per new delegation, `updated` per revocation), carrying the reason.

These routes store delegations only. Nothing reads them to decide authoring until the P15-C13-S02-T03 cutover.
"""

import uuid
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Connection

from dnd_ai.commands.authoring_delegations import (
    grant_character_authoring_delegation,
    revoke_character_authoring_delegation,
)
from dnd_ai.domain.access import AccessContext
from dnd_ai.domain.authoring_delegations import (
    DELEGATION_AUTHORITY,
    GRANT_COMMAND_NAME,
    REASON_MAX_LENGTH,
    REVOKE_COMMAND_NAME,
    normalize_operations,
    required_world_capabilities,
)
from dnd_ai.domain.authorization import AuthorizationPlan
from dnd_ai.domain.world_authority import WORLD_CANON_REVIEW
from dnd_ai.queries.authoring_delegations import list_character_authoring_delegations
from dnd_ai.queries.world_authority import resolve_world_authority

from ._authoring import (
    finish_campaign_idempotency,
    require_authoring_decisions,
    start_campaign_idempotency,
)
from ._shared import timeline_world_id
from .access import require_campaign_capability
from .audit import record_change_log
from .correlation import get_request_correlation_id
from .deps import get_connection, get_idempotency_key
from .r01_route_plans import get_authorization_plan

router = APIRouter(tags=["authoring-delegations"])

_BASE = "/campaigns/{campaign_id}/characters/{character_id}/authoring-delegations"
_CAPABILITY = "canon.edit"

#: The closed operation vocabulary (`AUTHORING_OPERATIONS`; equality pinned by a test).
Operation = Literal[
    "identity_edit",
    "lifecycle_submit",
    "lifecycle_publish",
    "lifecycle_archive_restore",
    "build_create_campaign_scoped",
]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class GrantRequest(_Strict):
    operations: list[Operation] = Field(min_length=1, max_length=5)
    reason: str = Field(min_length=1, max_length=REASON_MAX_LENGTH)


class RevokeRequest(_Strict):
    reason: str = Field(min_length=1, max_length=REASON_MAX_LENGTH)


_Access = Annotated[AccessContext, Depends(require_campaign_capability(_CAPABILITY))]
_Conn = Annotated[Connection, Depends(get_connection)]
_Plan = Annotated[AuthorizationPlan, Depends(get_authorization_plan)]
_Key = Annotated[str | None, Depends(get_idempotency_key)]
_Corr = Annotated[str | None, Depends(get_request_correlation_id)]


@router.get(_BASE)
def list_authoring_delegations_endpoint(
    character_id: uuid.UUID, access: _Access, connection: _Conn
) -> dict[str, Any]:
    world_id = timeline_world_id(connection, access.timeline_id)
    authority = resolve_world_authority(connection, user_id=access.user_id, world_id=world_id)
    steward = authority is not None and authority.has_capability(WORLD_CANON_REVIEW)
    rows = list_character_authoring_delegations(
        connection,
        world_id=world_id,
        character_id=character_id,
        campaign_id=None if steward else access.campaign_id,
    )
    return {
        "character_id": str(character_id),
        "scope": "world" if steward else "campaign",
        "delegations": [
            {
                "character_authoring_delegation_id": str(r.character_authoring_delegation_id),
                "campaign_id": str(r.campaign_id),
                "operation": r.operation,
                "reason": r.reason,
                "granted_by_user_id": str(r.granted_by_user_id),
                "granted_at": r.granted_at.isoformat(),
                "revoked_by_user_id": (
                    str(r.revoked_by_user_id) if r.revoked_by_user_id is not None else None
                ),
                "revoked_at": r.revoked_at.isoformat() if r.revoked_at is not None else None,
                "live": r.live,
            }
            for r in rows
        ],
    }


@router.post(_BASE)
def grant_authoring_delegation_endpoint(
    character_id: uuid.UUID,
    body: GrantRequest,
    response: Response,
    access: _Access,
    plan: _Plan,
    connection: _Conn,
    idempotency_key: _Key,
    correlation_id: _Corr,
) -> Any:
    # R01 (R-D4): every decision the command registers is in the plan before the idempotency start.
    for capability in required_world_capabilities(normalize_operations(body.operations)):
        require_authoring_decisions(connection, plan, access, world_capability=capability)
    idem = start_campaign_idempotency(
        connection,
        actor_user_id=access.user_id,
        campaign_id=access.campaign_id,
        idempotency_key=idempotency_key,
        command_name=GRANT_COMMAND_NAME,
        payload={"character_id": str(character_id), **body.model_dump(mode="json")},
        correlation_id=correlation_id,
        plan=plan,
    )
    if idem.replay is not None:
        return idem.replay
    result = grant_character_authoring_delegation(
        connection,
        campaign_id=access.campaign_id,
        character_id=character_id,
        actor_user_id=access.user_id,
        operations=list(body.operations),
        reason=body.reason,
        plan=plan,
    )
    for row in result.delegations:
        if row.created:
            record_change_log(
                connection,
                change_action_code="created",
                schema_name="character",
                table_name="character_authoring_delegations",
                record_id=row.character_authoring_delegation_id,
                entity_id=result.character_id,
                world_id=result.world_id,
                actor_user_id=access.user_id,
                correlation_id=correlation_id,
                command_name=GRANT_COMMAND_NAME,
                event_id=None,
                changed_fields={
                    "campaign_id": str(result.campaign_id),
                    "operation": row.operation,
                },
                reason=result.reason,
            )
    payload: dict[str, Any] = {
        "character_id": str(result.character_id),
        "campaign_id": str(result.campaign_id),
        "granted": result.granted,
        "character_authoring_delegation_ids": [
            str(row.character_authoring_delegation_id) for row in result.delegations
        ],
        "created_delegation_ids": [
            str(row.character_authoring_delegation_id) for row in result.delegations if row.created
        ],
        "operations": [row.operation for row in result.delegations],
    }
    response.status_code = 201 if result.granted else 200
    # The receipt keeps ids and flags; the operation codes are re-validated against the closed vocabulary.
    finish_campaign_idempotency(
        connection,
        idem,
        status_code=response.status_code,
        body=payload,
        validated_codes={"operations": list(normalize_operations(payload["operations"]))},
    )
    plan.finalize(connection)  # R01: the last statement
    return payload


@router.post(_BASE + "/{character_authoring_delegation_id}/revoke")
def revoke_authoring_delegation_endpoint(
    character_id: uuid.UUID,
    character_authoring_delegation_id: uuid.UUID,
    body: RevokeRequest,
    access: _Access,
    plan: _Plan,
    connection: _Conn,
    idempotency_key: _Key,
    correlation_id: _Corr,
) -> Any:
    # R01 (R-D4): every decision the command registers is in the plan before the idempotency start.
    require_authoring_decisions(connection, plan, access, world_capability=DELEGATION_AUTHORITY)
    idem = start_campaign_idempotency(
        connection,
        actor_user_id=access.user_id,
        campaign_id=access.campaign_id,
        idempotency_key=idempotency_key,
        command_name=REVOKE_COMMAND_NAME,
        payload={
            "character_id": str(character_id),
            "character_authoring_delegation_id": str(character_authoring_delegation_id),
            **body.model_dump(mode="json"),
        },
        correlation_id=correlation_id,
        plan=plan,
    )
    if idem.replay is not None:
        return idem.replay
    result = revoke_character_authoring_delegation(
        connection,
        campaign_id=access.campaign_id,
        character_id=character_id,
        delegation_id=character_authoring_delegation_id,
        actor_user_id=access.user_id,
        reason=body.reason,
        plan=plan,
    )
    if result.revoked:
        record_change_log(
            connection,
            change_action_code="updated",
            schema_name="character",
            table_name="character_authoring_delegations",
            record_id=result.character_authoring_delegation_id,
            entity_id=result.character_id,
            world_id=result.world_id,
            actor_user_id=access.user_id,
            correlation_id=correlation_id,
            command_name=REVOKE_COMMAND_NAME,
            event_id=None,
            changed_fields={
                "campaign_id": str(result.campaign_id),
                "operation": result.operation,
                "revoked": True,
            },
            reason=body.reason,
        )
    payload = {
        "character_authoring_delegation_id": str(result.character_authoring_delegation_id),
        "character_id": str(result.character_id),
        "operation": result.operation,
        "revoked": result.revoked,
    }
    finish_campaign_idempotency(connection, idem, status_code=200, body=payload)
    plan.finalize(connection)  # R01: the last statement
    return payload
