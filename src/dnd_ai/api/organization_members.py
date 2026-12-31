"""Organization members read (Phase 15 checkpoint 15.3A-2b, decision D-19).

    GET /campaigns/{id}/organizations/{organization_id}/members

`campaign.view`. An editor (`canon.edit`) sees every stint, private and archived ones included
(a GM-only field of the published definition, so a campaign-only GM sees it too), and the choices
for the organization's operational status, which is campaign state; everyone else sees the active,
public members they can independently discover, current and ended. Changing the stints themselves
edits shared world canon, so `can_edit` also needs the world Editor capability
(docs/adr/0020-scoped-system-world-and-campaign-roles.md): a campaign-only GM can read and set the
status but is not offered member or office changes. `authoring` carries the same per-record fields
every record read model carries. Every row carries `period_status`
against the caller's timeline clock (also returned as `as_of`) and `can_open`, which says whether
the member's own page opens for this caller (the rule the character reader uses). Memberships are
authored through the relationship endpoints (kind `membership`) and the status through the existing
organization status route.
"""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from sqlalchemy import Connection

from dnd_ai.domain.access import AccessContext
from dnd_ai.queries.entity_lifecycle import lifecycle_hidden_entity_ids
from dnd_ai.queries.organization_members import list_organization_members

from ._shared import timeline_world_id
from .access import (
    can_open_participant,
    record_authoring_response,
    require_campaign_capability,
)
from .deps import get_connection
from .errors import NotFoundError
from .world_explorer import resolve_world_entity_visibility

router = APIRouter(tags=["organization-members"])

_VIEW = "campaign.view"
_MANAGE = "canon.edit"


@router.get("/campaigns/{campaign_id}/organizations/{organization_id}/members")
def list_members_endpoint(
    organization_id: uuid.UUID,
    access: Annotated[AccessContext, Depends(require_campaign_capability(_VIEW))],
    connection: Annotated[Connection, Depends(get_connection)],
) -> dict[str, Any]:
    if not access.has_capability(_VIEW, entity_id=organization_id):
        raise NotFoundError()
    world_id = timeline_world_id(connection, access.timeline_id)
    editor = access.has_capability(_MANAGE, entity_id=organization_id)
    if organization_id in lifecycle_hidden_entity_ids(
        connection,
        world_id=world_id,
        mode="reference",
        viewer_user_id=access.user_id,
        campaign_id=access.campaign_id,
        can_edit_canon=editor,
    ):
        raise NotFoundError()
    result = list_organization_members(
        connection,
        organization_id=organization_id,
        world_id=world_id,
        timeline_id=access.timeline_id,
        visibility=resolve_world_entity_visibility(access, connection),
        include_private=editor,
    )
    if result is None:
        raise NotFoundError()
    authoring = record_authoring_response(
        connection, access=access, entity_type_code="organization"
    )
    return {
        "organization_id": str(result.organization_id),
        "status": result.status,
        "status_effective": result.status_effective,
        "status_takes_effect_later": result.status_takes_effect_later,
        # Member and office changes are relationship definitions (shared world canon): the
        # campaign editor must also hold the world Editor capability.
        "can_edit": editor and authoring.can_edit,
        # The operational status is campaign state (`campaign.organization_state`): campaign
        # authority alone, as its route enforces.
        "can_set_status": editor,
        "authoring": authoring.model_dump(),
        "as_of": result.as_of,
        "status_choices": (
            [{"value": v, "label": label} for v, label in result.status_choices] if editor else []
        ),
        "members": [
            {
                "relationship_id": str(m.relationship_id),
                "member_entity_id": str(m.member_entity_id),
                "member_name": m.member_name,
                "member_type_code": m.member_type_code,
                "role": m.role,
                "rank": m.rank,
                "is_public": m.is_public,
                "started": m.started,
                "ended": m.ended,
                "current": m.current,
                "lifecycle_status": m.lifecycle_status,
                "row_version": m.row_version,
                "period_status": m.period_status,
                "category": m.category,
                "can_open": can_open_participant(access, m.category, m.member_entity_id),
            }
            for m in result.members
        ],
    }
