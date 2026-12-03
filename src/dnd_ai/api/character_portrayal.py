"""Character-keyed GM portrayal endpoints (P15-C14-S02-T02; plan §3.3; OD-C14-3, owner-approved 2026-12-03).

    GET  /campaigns/{id}/authoring/characters/{character_id}/portrayal[?version=]
    POST /campaigns/{id}/authoring/characters/{character_id}/portrayal

Any character entity of the campaign's world (an NPC, a player character or a bare character). The payload is the
legacy NPC portrayal payload with `character_id` and `kind` in place of `npc_id`, and without the NPC detail level; the
legacy `/npcs/{npc_id}/portrayal` routes are unchanged and stay NPC-only.

Authority (route `canon.edit` first, always):

- **NPCs and bare characters:** the legacy two-key rule. Reading needs `world.canon.read_private`, writing
  `world.canon.edit`.
- **Player characters (OD-C14-3):** the read is C13's per-character private read (stewardship, any live delegation of
  the character to the route campaign, or the origin campaign before first publication), authorized and read by one
  statement (`dnd_ai.queries.character_private_read.gated_private_read_result`). The write is C13's `update` decision
  (stewardship, a live `identity_edit` delegation, or the origin campaign while `draft`), registered before the
  idempotency lookup and judged again under the character's lock and at the R01 final check. Controller or
  player-profile access alone grants nothing.

A refused caller gets the answer of an unknown id: 404 for a caller holding the world capability, 403 otherwise. The
profile is GM-only: never part of a player, character, public-profile or player-profile read, and never read by the AI
context builders.
"""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse
from sqlalchemy import Connection

from dnd_ai.commands.character_authoring import register_route_character_requirement
from dnd_ai.commands.npc_portrayal import ProfileResult, save_character_portrayal_profile
from dnd_ai.domain.access import AccessContext
from dnd_ai.domain.authoring import WorldAuthorityRequiredError
from dnd_ai.domain.authorization import AuthorizationPlan
from dnd_ai.domain.content_authoring import UPDATE
from dnd_ai.domain.npc_portrayal import FIELD_MAX_LENGTH, NOTE_MAX_LENGTH, PROFILE_FIELDS
from dnd_ai.domain.world_authority import WORLD_CANON_EDIT, WORLD_CANON_READ_PRIVATE
from dnd_ai.queries.character_authoring import PLAYER_CHARACTER, player_character_facts
from dnd_ai.queries.npc_portrayal import (
    CharacterPortrayalView,
    PortrayalRead,
    get_character_portrayal,
    portrayal_character_kind,
)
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
from .errors import NotFoundError
from .npc_portrayal import SavePortrayalRequest
from .r01_route_plans import get_authorization_plan

router = APIRouter(tags=["character-portrayal"])

_PATH = "/campaigns/{campaign_id}/authoring/characters/{character_id}/portrayal"
_COMMAND = "save_character_portrayal_profile"
_Access = Annotated[AccessContext, Depends(require_campaign_capability("canon.edit"))]
_Conn = Annotated[Connection, Depends(get_connection)]
_Plan = Annotated[AuthorizationPlan, Depends(get_authorization_plan)]
_Key = Annotated[str | None, Depends(get_idempotency_key)]
_Corr = Annotated[str | None, Depends(get_request_correlation_id)]


def _view_json(view: CharacterPortrayalView) -> dict[str, Any]:
    return {
        "character_id": str(view.character_id),
        "kind": view.kind,
        "name": view.name,
        "row_version": view.row_version,
        "canon_status": view.canon_status,
        "lifecycle_status": view.lifecycle_status,
        "current_version": view.current_version,
        "shown_version": view.shown_version,
        "fields": view.fields,
        "field_labels": [{"name": name, "label": label} for name, label in PROFILE_FIELDS],
        "limits": {"field_max_length": FIELD_MAX_LENGTH, "note_max_length": NOTE_MAX_LENGTH},
        "versions": [
            {
                "version_number": v.version_number,
                "created_at": v.created_at.isoformat(),
                "change_note": v.change_note,
            }
            for v in view.versions
        ],
        "can_edit": view.can_edit,
    }


def _holds(
    connection: Connection, access: AccessContext, world_id: uuid.UUID, capability: str
) -> bool:
    authority = resolve_world_authority(connection, user_id=access.user_id, world_id=world_id)
    return authority is not None and authority.has_capability(capability)


def _read(
    connection: Connection,
    access: AccessContext,
    world_id: uuid.UUID,
    character_id: uuid.UUID,
    version: int | None,
) -> dict[str, Any]:
    """The portrayal, or the unknown-id answer. A player character is decided in the disclosing statement; any other
    id needs `world.canon.read_private` first (the legacy dependency's 403), then is the 404 when unknown."""
    kind = portrayal_character_kind(connection, world_id=world_id, character_id=character_id)
    reader = False
    if kind != PLAYER_CHARACTER:
        reader = _holds(connection, access, world_id, WORLD_CANON_READ_PRIVATE)
        if not reader:
            raise WorldAuthorityRequiredError(
                f"user {access.user_id} lacks {WORLD_CANON_READ_PRIVATE} on world {world_id}"
            )
        if kind is None:
            raise NotFoundError()
    assert kind is not None
    result: PortrayalRead = get_character_portrayal(
        connection,
        access=access,
        world_id=world_id,
        character_id=character_id,
        kind=kind,
        version=version,
        world_private_reader=reader,
    )
    if result.view is not None:
        return _view_json(result.view)
    if result.world_private_reader:
        raise NotFoundError()
    raise WorldAuthorityRequiredError(f"no portrayal read of character {character_id}")


@router.get(_PATH)
def get_character_portrayal_endpoint(
    character_id: uuid.UUID,
    access: _Access,
    connection: _Conn,
    version: Annotated[int | None, Query(ge=1)] = None,
) -> dict[str, Any]:
    world_id = timeline_world_id(connection, access.timeline_id)
    return _read(connection, access, world_id, character_id, version)


@router.post(_PATH)
def save_character_portrayal_endpoint(
    character_id: uuid.UUID,
    body: SavePortrayalRequest,
    access: _Access,
    plan: _Plan,
    connection: _Conn,
    idempotency_key: _Key,
    correlation_id: _Corr,
) -> Any:
    world_id = timeline_world_id(connection, access.timeline_id)
    # Before the idempotency lookup (R01 plan 6.6, R-D4; C13): a player character's own `update` requirement (judged
    # at the final instant, so a keyed replay after a revocation is refused); otherwise the two-key rule.
    facts = player_character_facts(connection, world_id=world_id, character_id=character_id)
    if facts is not None:
        require_authoring_decisions(connection, plan, access, world_capability=None)
        register_route_character_requirement(
            connection,
            plan=plan,
            action=UPDATE,
            campaign_id=access.campaign_id,
            world_id=world_id,
            facts=facts,
        )
    else:
        require_authoring_decisions(connection, plan, access, world_capability=WORLD_CANON_EDIT)
    idem = start_campaign_idempotency(
        connection,
        actor_user_id=access.user_id,
        campaign_id=access.campaign_id,
        idempotency_key=idempotency_key,
        command_name=_COMMAND,
        payload={"character_id": str(character_id), **body.model_dump(mode="json")},
        correlation_id=correlation_id,
        plan=plan,
    )
    if idem.replay is not None:
        return idem.replay
    fields = {name: getattr(body, name) for name, _ in PROFILE_FIELDS}
    result: ProfileResult = save_character_portrayal_profile(
        connection,
        campaign_id=access.campaign_id,
        actor_user_id=access.user_id,
        character_id=character_id,
        expected_version=body.expected_version,
        fields=fields,
        change_note=body.change_note,
        plan=plan,
    )
    if result.changed:
        record_change_log(
            connection,
            change_action_code="created",
            schema_name="character",
            table_name="npc_portrayal_profiles",
            record_id=result.profile_id,
            entity_id=character_id,
            world_id=result.world_id,
            actor_user_id=access.user_id,
            correlation_id=correlation_id,
            command_name=_COMMAND,
            event_id=None,
            changed_fields=result.changed_fields or None,
        )
    # The response is the same protected read, decided in its own disclosing statement.
    response = {
        **_read(connection, access, world_id, character_id, None),
        "changed": result.changed,
    }
    finish_campaign_idempotency(connection, idem, status_code=200, body=response)
    plan.finalize(connection)  # R01: the last statement
    return JSONResponse(status_code=200, content=response)
