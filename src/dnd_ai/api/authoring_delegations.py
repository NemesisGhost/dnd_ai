"""Player-character authoring delegations (P15-C13-S02-T02; ADR 0021 §4.2-§4.3, OD-C13-8).

    GET  /campaigns/{campaign_id}/characters/{character_id}/authoring-delegations
    POST /campaigns/{campaign_id}/characters/{character_id}/authoring-delegations
    POST /campaigns/{campaign_id}/characters/{character_id}/authoring-delegations/{character_authoring_delegation_id}/revoke

Every route requires campaign `canon.edit` on the route campaign, checked by the dependency before the character is
resolved; Foundry principals are refused. Granting and revoking also need `world.canon.review` on the campaign's
world, and a grant needs each operation's matching world capability (`world.canon.edit` for `identity_edit`,
`lifecycle_submit` and `build_create_campaign_scoped`). The delegated campaign is the route campaign. Player
characters only. The operation codes are closed.

R01: **keyed-optional pre-write** plans since the P15-C13-S02-T03 cutover (`dnd_ai.commands.authoring_delegation_plans`):
the final-check snapshot reads delegations, so a route that writes them locks and judges everything before
`plan.finalize` and writes only declared steps after it. The route registers every authority requirement (campaign
`canon.edit`, `world.canon.review`, plus `world.canon.edit` when needed) **before** the key is reserved, so a replay is
judged against the caller's current authority at a fresh instant before the stored receipt leaves, and a replay runs no
effect (T02's receipt contract; correction F-1). The same key with another body is the idempotency conflict. An unkeyed
repeat is idempotent by state. One audit row per written row (`created` per new delegation, `updated` per revocation),
carrying the reason; the receipt keeps ids, flags and the validated operation codes only.
"""

import uuid
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Connection

from dnd_ai.commands.authoring_delegation_plans import (
    complete_receipt,
    prepare_grant,
    prepare_revoke,
    write_grant,
    write_revoke,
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
from dnd_ai.domain.data_classification import replay_body
from dnd_ai.domain.world_authority import WORLD_CANON_REVIEW
from dnd_ai.queries.authoring_delegations import list_character_authoring_delegations
from dnd_ai.queries.world_authority import resolve_world_authority

from ._authoring import require_authoring_decisions
from ._shared import timeline_world_id
from .access import require_campaign_capability
from .campaigns import _begin_lifecycle_request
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
_Corr = Annotated[str | None, Depends(get_request_correlation_id)]
_Key = Annotated[str | None, Depends(get_idempotency_key)]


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
    """201 when a delegation was created; 200 `granted: false` when every requested operation was already live."""
    # R01 (R-D4): every authority decision is in the plan before the key is reserved, so a replay is judged by it.
    for capability in required_world_capabilities(normalize_operations(body.operations)):
        require_authoring_decisions(connection, plan, access, world_capability=capability)
    replay, reservation_id = _begin_lifecycle_request(
        plan=plan,
        connection=connection,
        access=access,
        idempotency_key=idempotency_key,
        correlation_id=correlation_id,
        command_name=GRANT_COMMAND_NAME,
        payload={"character_id": str(character_id), **body.model_dump(mode="json")},
    )
    if replay is not None:
        return replay
    prepared = prepare_grant(
        connection,
        plan,
        campaign_id=access.campaign_id,
        character_id=character_id,
        actor_user_id=access.user_id,
        operations=list(body.operations),
        reason=body.reason,
        reservation_id=reservation_id,
    )
    plan.finalize(connection)
    rows = write_grant(
        connection,
        plan,
        prepared,
        campaign_id=access.campaign_id,
        character_id=character_id,
        actor_user_id=access.user_id,
        correlation_id=correlation_id,
    )
    granted = any(row.created for row in rows)
    response.status_code = 201 if granted else 200
    payload: dict[str, Any] = {
        "character_id": str(character_id),
        "campaign_id": str(access.campaign_id),
        "granted": granted,
        "character_authoring_delegation_ids": [
            str(row.character_authoring_delegation_id) for row in rows
        ],
        "created_delegation_ids": [
            str(row.character_authoring_delegation_id) for row in rows if row.created
        ],
        "operations": [row.operation for row in rows],
    }
    # The receipt keeps ids and flags; the operation codes are re-validated against the closed vocabulary.
    complete_receipt(
        connection,
        plan,
        reservation_id,
        status=response.status_code,
        body={
            **replay_body(payload),
            "operations": list(normalize_operations(payload["operations"])),
        },
    )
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
    """`revoked` is false when the delegation was already revoked (nothing written, nothing audited)."""
    require_authoring_decisions(connection, plan, access, world_capability=DELEGATION_AUTHORITY)
    replay, reservation_id = _begin_lifecycle_request(
        plan=plan,
        connection=connection,
        access=access,
        idempotency_key=idempotency_key,
        correlation_id=correlation_id,
        command_name=REVOKE_COMMAND_NAME,
        payload={
            "character_id": str(character_id),
            "character_authoring_delegation_id": str(character_authoring_delegation_id),
            **body.model_dump(mode="json"),
        },
    )
    if replay is not None:
        return replay
    prepared = prepare_revoke(
        connection,
        plan,
        campaign_id=access.campaign_id,
        character_id=character_id,
        delegation_id=character_authoring_delegation_id,
        actor_user_id=access.user_id,
        reason=body.reason,
        reservation_id=reservation_id,
    )
    plan.finalize(connection)
    revoked = write_revoke(
        connection,
        plan,
        prepared,
        campaign_id=access.campaign_id,
        character_id=character_id,
        actor_user_id=access.user_id,
        correlation_id=correlation_id,
    )
    payload = {
        "character_authoring_delegation_id": str(character_authoring_delegation_id),
        "character_id": str(character_id),
        "operation": prepared.operation,
        "revoked": revoked,
    }
    complete_receipt(connection, plan, reservation_id, status=200, body=replay_body(payload))
    return payload
