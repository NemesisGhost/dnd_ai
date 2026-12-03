"""Shared canon-lifecycle endpoints (Phase 14).

    GET  /campaigns/{campaign_id}/entities/{entity_id}/lifecycle
    GET  /campaigns/{campaign_id}/entities/{entity_id}/lifecycle/replacement-candidates
    POST /campaigns/{campaign_id}/entities/{entity_id}/lifecycle/submit-for-review
    POST …/return-to-draft | approve | reject | publish | supersede | archive | restore | delete-draft

Every route requires `canon.edit` in the campaign, checked by the dependency
**before** the entity is resolved (so a player learns nothing about which
entities exist) and re-checked under lock by the command; Foundry principals are
rejected. An entity of another world is the same 404 as a missing one. The
creator of a draft gets no authority from having created it. Campaign-scoped
idempotency; one audit row per durable record (`status_changed` carries the
previous and new canon codes, `archived`/`restored` the lifecycle codes, and
`deleted` a bounded `{canonical_name, entity_type_code}` because the row is
gone).
"""

import dataclasses
import uuid
from collections.abc import Callable
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Connection, text

from dnd_ai.commands._revisions import REVISION_LIFECYCLE, capture_revision
from dnd_ai.commands.entity_lifecycle import (
    EntityTransitionResult,
    approve_entity,
    archive_entity,
    delete_draft_entity,
    lifecycle_world_capability_of,
    publish_entity_as_canon,
    register_character_lifecycle_requirement,
    reject_entity,
    restore_entity,
    return_entity_to_draft,
    submit_entity_for_review,
    supersede_entity,
)
from dnd_ai.domain.access import AccessContext
from dnd_ai.domain.authorization import AuthorizationPlan
from dnd_ai.domain.entity_lifecycle import (
    APPROVE,
    ARCHIVE,
    DELETE_DRAFT,
    PUBLISH,
    REJECT,
    RESTORE,
    RETURN_TO_DRAFT,
    SUBMIT_FOR_REVIEW,
    SUPERSEDE,
)
from dnd_ai.domain.record_authoring import CAMPAIGN_ORIGINATED_TYPES, authorized_record_actions
from dnd_ai.domain.world_authority import WORLD_CANON_READ_PRIVATE
from dnd_ai.queries.character_private_read import gated_private_read_result, is_player_character
from dnd_ai.queries.entity_lifecycle import (
    LIFECYCLE_PARTS,
    build_entity_lifecycle,
    get_entity_lifecycle,
    lifecycle_params,
    list_replacement_candidates,
)
from dnd_ai.queries.npc_authoring import (
    linked_location_params,
    linked_origin_hidden,
    origin_location_part,
    without_publish_preview,
)

from ._authoring import begin_planned_idempotent_request, require_authoring_decisions
from ._shared import timeline_world_id
from .access import (
    require_campaign_capability,
    require_world_capability_for_campaign,
    resolve_record_authoring,
)
from .audit import record_change_log
from .correlation import get_request_correlation_id
from .deps import get_connection, get_idempotency_key
from .errors import InvalidCursorError, NotFoundError
from .idempotency import IdempotentReplay, complete_idempotent_request
from .pagination import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE, build_page, decode_typed_cursor
from .r01_route_plans import get_authorization_plan

router = APIRouter(tags=["entity-lifecycle"])

_BASE = "/campaigns/{campaign_id}/entities/{entity_id}/lifecycle"
_CANDIDATE_KEYSET = "replacement_candidates"
_CAPABILITY = "canon.edit"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class VersionOnlyRequest(_Strict):
    expected_row_version: int = Field(ge=1)


class ReasonRequest(_Strict):
    expected_row_version: int = Field(ge=1)
    reason: str | None = Field(default=None, max_length=1000)


class RequiredReasonRequest(_Strict):
    expected_row_version: int = Field(ge=1)
    reason: str = Field(min_length=1, max_length=1000)


class SupersedeRequest(_Strict):
    expected_row_version: int = Field(ge=1)
    replacement_entity_id: uuid.UUID
    replacement_expected_row_version: int = Field(ge=1)


def _require_private_read(
    connection: Connection, access: AccessContext, entity_type_code: str
) -> None:
    """The lifecycle view of shared world canon needs `world.canon.read_private`
    (docs/adr/0020-scoped-system-world-and-campaign-roles.md, D6). The
    campaign-originated records (item instances, E2) stay readable with campaign
    authority alone, as their authoring is. A player character's lifecycle panel is
    read and authorized by one statement instead (`_player_character_view`); its
    replacement candidates list other records and stays world-scoped here."""
    if entity_type_code in CAMPAIGN_ORIGINATED_TYPES:
        return
    require_world_capability_for_campaign(
        connection, access=access, world_capability=WORLD_CANON_READ_PRIVATE
    )


@router.get(_BASE)
def get_entity_lifecycle_endpoint(
    entity_id: uuid.UUID,
    access: Annotated[AccessContext, Depends(require_campaign_capability(_CAPABILITY))],
    connection: Annotated[Connection, Depends(get_connection)],
) -> dict[str, Any]:
    world_id = timeline_world_id(connection, access.timeline_id)
    if is_player_character(connection, world_id=world_id, entity_id=entity_id):
        # P15-C13-S02-T03 correction F-3: the panel is authorized and read by one statement.
        gated = gated_private_read_result(
            connection,
            access=access,
            world_id=world_id,
            character_id=entity_id,
            parts=(*LIFECYCLE_PARTS, origin_location_part("e")),
            params={**lifecycle_params(world_id, entity_id), **linked_location_params()},
        )
        parts = gated.parts
        view = (
            None
            if parts is None
            else build_entity_lifecycle(connection, entity_id=entity_id, parts=parts)
        )
        if view is None or parts is None:
            raise NotFoundError()
        # correction C-1: nothing derived from a linked location the reader may not see (the publish preview)
        denied: frozenset[uuid.UUID] = frozenset()
        if gated.snapshot is not None and gated.snapshot.access is not None:
            denied = frozenset(
                gated.snapshot.access.resource_grant_targets("campaign.view", "entity_id")[0]
            )
        if linked_origin_hidden(parts, denied):
            available, blocked = without_publish_preview(
                list(view.available_actions), list(view.blocked_actions)
            )
            view = dataclasses.replace(view, available_actions=available, blocked_actions=blocked)
    else:
        view = get_entity_lifecycle(connection, world_id=world_id, entity_id=entity_id)
        if view is None:
            raise NotFoundError()
        _require_private_read(connection, access, view.entity_type_code)
    authoring = resolve_record_authoring(
        connection, access=access, entity_type_code=view.entity_type_code, entity_id=entity_id
    )
    # Only the actions this caller holds on the world are offered, from both lists: the same
    # mapping the lifecycle commands enforce (`dnd_ai.domain.record_authoring`).
    available, blocked = authorized_record_actions(
        view.available_actions, view.blocked_actions, authoring=authoring
    )
    return {
        "entity_id": str(view.entity_id),
        "entity_type_code": view.entity_type_code,
        "canonical_name": view.canonical_name,
        "canon_status": view.canon_status,
        "lifecycle_status": view.lifecycle_status,
        "row_version": view.row_version,
        "lifecycle_managed": view.lifecycle_managed,
        "superseded_by": (
            None
            if view.superseded_by_entity_id is None
            else {
                "entity_id": str(view.superseded_by_entity_id),
                "canonical_name": view.superseded_by_name,
            }
        ),
        "available_actions": available,
        "blocked_actions": [{"action": b.action, "reason": b.reason} for b in blocked],
        "authoring": authoring.as_json(),
    }


@router.get(_BASE + "/replacement-candidates")
def list_replacement_candidates_endpoint(
    entity_id: uuid.UUID,
    access: Annotated[AccessContext, Depends(require_campaign_capability(_CAPABILITY))],
    connection: Annotated[Connection, Depends(get_connection)],
    q: Annotated[str | None, Query(max_length=200)] = None,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
    cursor: Annotated[str | None, Query(max_length=2048)] = None,
) -> dict[str, Any]:
    world_id = timeline_world_id(connection, access.timeline_id)
    current = get_entity_lifecycle(connection, world_id=world_id, entity_id=entity_id)
    if current is None:
        raise NotFoundError()
    _require_private_read(connection, access, current.entity_type_code)
    decoded = decode_typed_cursor(cursor, keyset=_CANDIDATE_KEYSET, fields=["str", "uuid"])
    after: tuple[str, uuid.UUID] | None = None
    if decoded is not None:
        after_name, after_id = decoded
        if not isinstance(after_name, str) or not isinstance(after_id, uuid.UUID):
            raise InvalidCursorError()
        after = (after_name, after_id)
    rows = list_replacement_candidates(
        connection,
        world_id=world_id,
        entity_id=entity_id,
        query_text=q.strip() if q and q.strip() else None,
        limit=limit,
        after=after,
    )
    page = build_page(
        rows,
        limit=limit,
        keyset=_CANDIDATE_KEYSET,
        cursor_key=lambda r: (r.name_sort, r.entity_id),
    )
    return {
        "items": [
            {
                "entity_id": str(r.entity_id),
                "canonical_name": r.canonical_name,
                "canon_status": r.canon_status,
                "row_version": r.row_version,
            }
            for r in page.items
        ],
        "next_cursor": page.next_cursor,
    }


def _audit_transition(
    connection: Connection,
    *,
    result: EntityTransitionResult,
    command_name: str,
    access: AccessContext,
    correlation_id: str | None,
    reason: str | None,
    lifecycle_action: str | None = None,
) -> None:
    """One audit row for the entity. Canon transitions record canon codes under
    `status_changed`; archive/restore record lifecycle codes; delete-draft
    records a bounded snapshot because the row no longer exists."""
    if result.deleted:
        action = "deleted"
        previous, new = None, None
    elif lifecycle_action is not None:
        action = lifecycle_action
        previous, new = result.previous_lifecycle_status, result.lifecycle_status
    else:
        action = "status_changed"
        previous, new = result.previous_canon_status, result.canon_status
    changed_fields: dict[str, object] = dict(result.changed_fields or {})
    if command_name == "approve_entity" and not result.deleted:
        # Decision D-25: approving one's own work is allowed and audited. The approver is the
        # author of the latest revision before this one (the submission or the last edit).
        latest_author = connection.execute(
            text("""
                SELECT created_by_user_id FROM core.entity_revisions
                WHERE entity_id = :e AND row_version < :v
                ORDER BY row_version DESC LIMIT 1
            """),
            {"e": result.entity_id, "v": result.row_version},
        ).scalar()
        if latest_author is not None and latest_author == access.user_id:
            changed_fields["self_approved"] = True
    record_change_log(
        connection,
        change_action_code=action,
        schema_name="core",
        table_name="entities",
        record_id=result.entity_id,
        entity_id=None if result.deleted else result.entity_id,
        world_id=result.world_id,
        actor_user_id=access.user_id,
        correlation_id=correlation_id,
        command_name=command_name,
        event_id=None,
        previous_status=previous,
        new_status=new,
        changed_fields=changed_fields or None,
        reason=reason,
    )
    if not result.deleted:
        # Canonical revision history (15.2R): the statuses as of this version.
        capture_revision(
            connection,
            entity_id=result.entity_id,
            world_id=result.world_id,
            row_version=result.row_version,
            kind=REVISION_LIFECYCLE,
            snapshot={
                "canon_status": result.canon_status,
                "lifecycle_status": result.lifecycle_status,
            },
            actor_user_id=access.user_id,
            correlation_id=correlation_id,
        )


def _run(
    *,
    command_name: str,
    entity_id: uuid.UUID,
    access: AccessContext,
    connection: Connection,
    idempotency_key: str | None,
    correlation_id: str | None,
    payload: dict[str, Any],
    run: Callable[[], EntityTransitionResult],
    reason: str | None = None,
    lifecycle_action: str | None = None,
    plan: AuthorizationPlan,
    action: str,
) -> Any:
    # R01 plan 6.6 (R-D4): the decisions the command registers (campaign `canon.edit`, then the world
    # capability this action needs on this entity type) are in the plan before the key is looked up,
    # because a replay finalizes the plan before any command runs. Unlocked read; no row lock.
    require_authoring_decisions(
        connection,
        plan,
        access,
        world_capability=lifecycle_world_capability_of(
            connection,
            entity_id=entity_id,
            action=action,
            campaign_id=access.campaign_id,
            actor_user_id=access.user_id,
        ),
    )
    # P15-C13-S02-T03: a player character's own requirement joins them (it is decided per character, not by type).
    register_character_lifecycle_requirement(
        connection,
        plan=plan,
        entity_id=entity_id,
        action=action,
        campaign_id=access.campaign_id,
        world_id=timeline_world_id(connection, access.timeline_id),
        actor_user_id=access.user_id,
    )
    reservation_id: uuid.UUID | None = None
    if idempotency_key is not None:
        outcome = begin_planned_idempotent_request(
            connection,
            plan=plan,
            actor_user_id=access.user_id,
            campaign_id=access.campaign_id,
            idempotency_key=idempotency_key,
            command_name=command_name,
            payload={"entity_id": str(entity_id), **payload},
            correlation_id=correlation_id,
        )
        if isinstance(outcome, IdempotentReplay):
            # R01 plan 6.6 (R-D4): the stored receipt leaves only after the plan's requirements hold
            # in a fresh snapshot; a replay writes nothing, so the finalize is its last statement.
            plan.finalize(connection)
            return JSONResponse(
                status_code=outcome.response_status_code, content=outcome.response_body
            )
        reservation_id = outcome.idempotent_request_id

    result = run()
    _audit_transition(
        connection,
        result=result,
        command_name=command_name,
        access=access,
        correlation_id=correlation_id,
        reason=reason,
        lifecycle_action=lifecycle_action,
    )
    if result.replacement is not None:
        _audit_transition(
            connection,
            result=result.replacement,
            command_name=command_name,
            access=access,
            correlation_id=correlation_id,
            reason=None,
        )
    response: dict[str, Any]
    if result.deleted:
        response = {"entity_id": str(result.entity_id), "deleted": True}
    else:
        response = {
            "entity_id": str(result.entity_id),
            "canon_status": result.canon_status,
            "lifecycle_status": result.lifecycle_status,
            "row_version": result.row_version,
        }
    if reservation_id is not None:
        complete_idempotent_request(
            connection,
            idempotent_request_id=reservation_id,
            response_status_code=200,
            response_body=response,
        )
    plan.finalize(connection)  # R01: the last statement
    return response


def _clean(reason: str | None) -> str | None:
    return reason.strip() if reason and reason.strip() else None


_Access = Annotated[AccessContext, Depends(require_campaign_capability(_CAPABILITY))]
# Reads of the private side of shared world canon (drafts, GM-only prep, revisions,
# provenance, sources, the review queue) also need `world.canon.read_private`
# (docs/adr/0020-scoped-system-world-and-campaign-roles.md, D6).
_PrivateRead = Annotated[
    AccessContext,
    Depends(require_campaign_capability(_CAPABILITY, world_capability=WORLD_CANON_READ_PRIVATE)),
]
_Conn = Annotated[Connection, Depends(get_connection)]
_Plan = Annotated[AuthorizationPlan, Depends(get_authorization_plan)]
_Key = Annotated[str | None, Depends(get_idempotency_key)]
_Corr = Annotated[str | None, Depends(get_request_correlation_id)]


@router.post(_BASE + "/submit-for-review")
def submit_for_review_endpoint(
    entity_id: uuid.UUID,
    body: VersionOnlyRequest,
    access: _Access,
    plan: _Plan,
    connection: _Conn,
    idempotency_key: _Key,
    correlation_id: _Corr,
) -> Any:
    return _run(
        command_name="submit_entity_for_review",
        action=SUBMIT_FOR_REVIEW,
        entity_id=entity_id,
        access=access,
        connection=connection,
        idempotency_key=idempotency_key,
        correlation_id=correlation_id,
        payload=body.model_dump(mode="json"),
        run=lambda: submit_entity_for_review(
            connection,
            campaign_id=access.campaign_id,
            entity_id=entity_id,
            actor_user_id=access.user_id,
            expected_row_version=body.expected_row_version,
            plan=plan,
        ),
        plan=plan,
    )


@router.post(_BASE + "/return-to-draft")
def return_to_draft_endpoint(
    entity_id: uuid.UUID,
    body: ReasonRequest,
    access: _Access,
    plan: _Plan,
    connection: _Conn,
    idempotency_key: _Key,
    correlation_id: _Corr,
) -> Any:
    return _run(
        command_name="return_entity_to_draft",
        action=RETURN_TO_DRAFT,
        entity_id=entity_id,
        access=access,
        connection=connection,
        idempotency_key=idempotency_key,
        correlation_id=correlation_id,
        payload=body.model_dump(mode="json"),
        reason=_clean(body.reason),
        run=lambda: return_entity_to_draft(
            connection,
            campaign_id=access.campaign_id,
            entity_id=entity_id,
            actor_user_id=access.user_id,
            expected_row_version=body.expected_row_version,
            reason=body.reason,
            plan=plan,
        ),
        plan=plan,
    )


@router.post(_BASE + "/approve")
def approve_endpoint(
    entity_id: uuid.UUID,
    body: VersionOnlyRequest,
    access: _Access,
    plan: _Plan,
    connection: _Conn,
    idempotency_key: _Key,
    correlation_id: _Corr,
) -> Any:
    return _run(
        command_name="approve_entity",
        action=APPROVE,
        entity_id=entity_id,
        access=access,
        connection=connection,
        idempotency_key=idempotency_key,
        correlation_id=correlation_id,
        payload=body.model_dump(mode="json"),
        run=lambda: approve_entity(
            connection,
            campaign_id=access.campaign_id,
            entity_id=entity_id,
            actor_user_id=access.user_id,
            expected_row_version=body.expected_row_version,
            plan=plan,
        ),
        plan=plan,
    )


@router.post(_BASE + "/reject")
def reject_endpoint(
    entity_id: uuid.UUID,
    body: ReasonRequest,
    access: _Access,
    plan: _Plan,
    connection: _Conn,
    idempotency_key: _Key,
    correlation_id: _Corr,
) -> Any:
    return _run(
        command_name="reject_entity",
        action=REJECT,
        entity_id=entity_id,
        access=access,
        connection=connection,
        idempotency_key=idempotency_key,
        correlation_id=correlation_id,
        payload=body.model_dump(mode="json"),
        reason=_clean(body.reason),
        run=lambda: reject_entity(
            connection,
            campaign_id=access.campaign_id,
            entity_id=entity_id,
            actor_user_id=access.user_id,
            expected_row_version=body.expected_row_version,
            reason=body.reason,
            plan=plan,
        ),
        plan=plan,
    )


@router.post(_BASE + "/publish")
def publish_endpoint(
    entity_id: uuid.UUID,
    body: VersionOnlyRequest,
    access: _Access,
    plan: _Plan,
    connection: _Conn,
    idempotency_key: _Key,
    correlation_id: _Corr,
) -> Any:
    return _run(
        command_name="publish_entity_as_canon",
        action=PUBLISH,
        entity_id=entity_id,
        access=access,
        connection=connection,
        idempotency_key=idempotency_key,
        correlation_id=correlation_id,
        payload=body.model_dump(mode="json"),
        run=lambda: publish_entity_as_canon(
            connection,
            campaign_id=access.campaign_id,
            entity_id=entity_id,
            actor_user_id=access.user_id,
            expected_row_version=body.expected_row_version,
            plan=plan,
        ),
        plan=plan,
    )


@router.post(_BASE + "/supersede")
def supersede_endpoint(
    entity_id: uuid.UUID,
    body: SupersedeRequest,
    access: _Access,
    plan: _Plan,
    connection: _Conn,
    idempotency_key: _Key,
    correlation_id: _Corr,
) -> Any:
    return _run(
        command_name="supersede_entity",
        action=SUPERSEDE,
        entity_id=entity_id,
        access=access,
        connection=connection,
        idempotency_key=idempotency_key,
        correlation_id=correlation_id,
        payload=body.model_dump(mode="json"),
        run=lambda: supersede_entity(
            connection,
            campaign_id=access.campaign_id,
            entity_id=entity_id,
            actor_user_id=access.user_id,
            expected_row_version=body.expected_row_version,
            replacement_entity_id=body.replacement_entity_id,
            replacement_expected_row_version=body.replacement_expected_row_version,
            plan=plan,
        ),
        plan=plan,
    )


@router.post(_BASE + "/archive")
def archive_endpoint(
    entity_id: uuid.UUID,
    body: ReasonRequest,
    access: _Access,
    plan: _Plan,
    connection: _Conn,
    idempotency_key: _Key,
    correlation_id: _Corr,
) -> Any:
    return _run(
        command_name="archive_entity",
        action=ARCHIVE,
        entity_id=entity_id,
        access=access,
        connection=connection,
        idempotency_key=idempotency_key,
        correlation_id=correlation_id,
        payload=body.model_dump(mode="json"),
        reason=_clean(body.reason),
        lifecycle_action="archived",
        run=lambda: archive_entity(
            connection,
            campaign_id=access.campaign_id,
            entity_id=entity_id,
            actor_user_id=access.user_id,
            expected_row_version=body.expected_row_version,
            reason=body.reason,
            plan=plan,
        ),
        plan=plan,
    )


@router.post(_BASE + "/restore")
def restore_endpoint(
    entity_id: uuid.UUID,
    body: RequiredReasonRequest,
    access: _Access,
    plan: _Plan,
    connection: _Conn,
    idempotency_key: _Key,
    correlation_id: _Corr,
) -> Any:
    return _run(
        command_name="restore_entity",
        action=RESTORE,
        entity_id=entity_id,
        access=access,
        connection=connection,
        idempotency_key=idempotency_key,
        correlation_id=correlation_id,
        payload=body.model_dump(mode="json"),
        reason=_clean(body.reason),
        lifecycle_action="restored",
        run=lambda: restore_entity(
            connection,
            campaign_id=access.campaign_id,
            entity_id=entity_id,
            actor_user_id=access.user_id,
            expected_row_version=body.expected_row_version,
            reason=body.reason,
            plan=plan,
        ),
        plan=plan,
    )


@router.post(_BASE + "/delete-draft")
def delete_draft_endpoint(
    entity_id: uuid.UUID,
    body: RequiredReasonRequest,
    access: _Access,
    plan: _Plan,
    connection: _Conn,
    idempotency_key: _Key,
    correlation_id: _Corr,
) -> Any:
    return _run(
        command_name="delete_draft_entity",
        action=DELETE_DRAFT,
        entity_id=entity_id,
        access=access,
        connection=connection,
        idempotency_key=idempotency_key,
        correlation_id=correlation_id,
        payload=body.model_dump(mode="json"),
        reason=_clean(body.reason),
        run=lambda: delete_draft_entity(
            connection,
            campaign_id=access.campaign_id,
            entity_id=entity_id,
            actor_user_id=access.user_id,
            expected_row_version=body.expected_row_version,
            reason=body.reason,
            plan=plan,
        ),
        plan=plan,
    )
