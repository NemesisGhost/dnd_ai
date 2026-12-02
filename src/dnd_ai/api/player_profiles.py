"""Character player-profile reads and the controller edit (P03-A A5a; P15-C12-S01-T01 and T02).

    GET  /campaigns/{campaign_id}/characters/{character_id}/player-profile
    GET  /campaigns/{campaign_id}/characters/{character_id}/player-profile/versions/{profile_row_version}
    POST /campaigns/{campaign_id}/characters/{character_id}/player-profile

The route dependency is `campaign.view`, not `canon.edit`: the controller read reuses these
routes and controllers need not hold `canon.edit` (D15). The read rule runs in the query
(`may_read_player_profile`: effective character-scoped `canon.edit`, or a live in-effect control
assignment of the character), and a
caller who fails it gets the same generic 404 as for a missing profile version or a non-canon
character; no body says whether a profile exists.

The POST (P15-C12-S01-T02) is the controller edit: the route dependency is again `campaign.view`, and the edit
rule (a live, in-effect control assignment of the character, no whole-character deny, no `canon.edit`) runs in a
pre-check before the idempotency lookup, so a caller who lost control cannot replay a stored edit. It is keyed and
optional, writes one audit row of field codes and a receipt with no text, and ends in the plan's final check. The
text appears only in an authorized read's response.
"""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Response
from pydantic import Field, model_validator
from sqlalchemy import Connection

from dnd_ai.commands.player_profiles import (
    edit_character_player_profile,
    require_may_edit_player_profile,
)
from dnd_ai.domain.access import AccessContext
from dnd_ai.domain.authorization import AuthorizationPlan
from dnd_ai.domain.player_profiles import (
    PLAYER_PROFILE_FIELDS,
    PLAYER_PROFILE_TEXT_MAX_LENGTH,
    player_profile_receipt_codes,
)
from dnd_ai.queries.player_profiles import read_player_profile, read_player_profile_version

from ._authoring import (
    BaseAuthoringRequest,
    finish_campaign_idempotency,
    start_campaign_idempotency,
)
from ._shared import timeline_world_id
from .access import active_account_requirement, require_campaign_capability
from .audit import record_change_log
from .correlation import get_request_correlation_id
from .deps import get_connection, get_idempotency_key
from .errors import NotFoundError
from .r01_route_plans import get_authorization_plan

router = APIRouter(tags=["character-player-profile"])

_BASE = "/campaigns/{campaign_id}/characters/{character_id}/player-profile"

_view_access = require_campaign_capability("campaign.view")

_Conn = Annotated[Connection, Depends(get_connection)]
_Plan = Annotated[AuthorizationPlan, Depends(get_authorization_plan)]
_Key = Annotated[str | None, Depends(get_idempotency_key)]
_Corr = Annotated[str | None, Depends(get_request_correlation_id)]

_EDIT_COMMAND = "edit_character_player_profile"

_MAX_ROW_VERSION = 9_223_372_036_854_775_807  # BIGINT
_MAX_ROW_VERSION_DIGITS = len(str(_MAX_ROW_VERSION))


class EditCharacterPlayerProfileRequest(BaseAuthoringRequest):
    """`expected_row_version` is required: `null` means "there is no profile yet". A field left out is untouched;
    an explicit `null` (or blank text) clears it. At least one of the eleven D13 fields must be present."""

    expected_row_version: int | None = Field(ge=1)
    portrayal_guidance: str | None = Field(default=None, max_length=PLAYER_PROFILE_TEXT_MAX_LENGTH)
    personality: str | None = Field(default=None, max_length=PLAYER_PROFILE_TEXT_MAX_LENGTH)
    ideals: str | None = Field(default=None, max_length=PLAYER_PROFILE_TEXT_MAX_LENGTH)
    bonds: str | None = Field(default=None, max_length=PLAYER_PROFILE_TEXT_MAX_LENGTH)
    flaws: str | None = Field(default=None, max_length=PLAYER_PROFILE_TEXT_MAX_LENGTH)
    goals: str | None = Field(default=None, max_length=PLAYER_PROFILE_TEXT_MAX_LENGTH)
    fears: str | None = Field(default=None, max_length=PLAYER_PROFILE_TEXT_MAX_LENGTH)
    loyalties: str | None = Field(default=None, max_length=PLAYER_PROFILE_TEXT_MAX_LENGTH)
    boundaries: str | None = Field(default=None, max_length=PLAYER_PROFILE_TEXT_MAX_LENGTH)
    speech_patterns: str | None = Field(default=None, max_length=PLAYER_PROFILE_TEXT_MAX_LENGTH)
    profile_notes: str | None = Field(default=None, max_length=PLAYER_PROFILE_TEXT_MAX_LENGTH)

    @model_validator(mode="after")
    def _names_a_field(self) -> "EditCharacterPlayerProfileRequest":
        if not any(name in self.model_fields_set for name in PLAYER_PROFILE_FIELDS):
            raise ValueError("name at least one player-profile field")
        return self


def _edit_precheck(
    character_id: uuid.UUID,
    access: Annotated[AccessContext, Depends(_view_access)],
    connection: _Conn,
    plan: _Plan,
) -> None:
    """Before the idempotency lookup and the body: the caller's active account, then the controller edit rule (404 or
    403 `player_profile_edit_denied`). Both are judged again by the plan's final check, a keyed replay's included: a
    replay never runs the command, so the shared prefix's account lock and check do not cover it (review F2)."""
    plan.require(connection, active_account_requirement())
    require_may_edit_player_profile(connection, access=access, character_id=character_id, plan=plan)


def _parse_row_version(segment: str) -> int | None:
    """The version a path segment names, or `None` when it names none (the generic 404).

    ASCII digits only, so a superscript digit is not a number. Leading zeros are dropped *before*
    the length is bounded, so `0001` still names version 1, and anything with more significant
    digits than the largest BIGINT is refused without ever being converted: `int()` raises on a
    string beyond Python's integer-conversion limit (4,300 digits), and that error would otherwise
    escape as a `400 validation_failed` that names this resource's profile route differently from
    every other miss."""
    if not (segment.isascii() and segment.isdigit()):
        return None
    significant = segment.lstrip("0")
    if not significant or len(significant) > _MAX_ROW_VERSION_DIGITS:
        return None
    value = int(significant)
    return value if value <= _MAX_ROW_VERSION else None


@router.get(_BASE)
def get_character_player_profile_endpoint(
    character_id: uuid.UUID,
    access: Annotated[AccessContext, Depends(_view_access)],
    connection: _Conn,
) -> dict[str, Any]:
    view = read_player_profile(connection, access=access, character_id=character_id)
    if view is None:
        raise NotFoundError()
    return view


@router.get(_BASE + "/versions/{profile_row_version}")
def get_character_player_profile_version_endpoint(
    character_id: uuid.UUID,
    profile_row_version: str,
    access: Annotated[AccessContext, Depends(_view_access)],
    connection: _Conn,
) -> dict[str, Any]:
    # A segment that is not a version number names nothing: the same 404 as a missing version (and
    # the route manifest's generic probes substitute a UUID here).
    number = _parse_row_version(profile_row_version)
    if number is None:
        raise NotFoundError()
    version = read_player_profile_version(
        connection, access=access, character_id=character_id, profile_row_version=number
    )
    if version is None:
        raise NotFoundError()
    return version


@router.post(_BASE)
def edit_character_player_profile_endpoint(
    character_id: uuid.UUID,
    body: EditCharacterPlayerProfileRequest,
    response: Response,
    access: Annotated[AccessContext, Depends(_view_access)],
    _precheck: Annotated[None, Depends(_edit_precheck)],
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
        command_name=_EDIT_COMMAND,
        payload={
            "character_id": str(character_id),
            **body.model_dump(mode="json", exclude_unset=True),
        },
        correlation_id=correlation_id,
        plan=plan,
    )
    if idem.replay is not None:
        return idem.replay
    result = edit_character_player_profile(
        connection,
        campaign_id=access.campaign_id,
        character_id=character_id,
        actor_user_id=access.user_id,
        expected_row_version=body.expected_row_version,
        fields={
            name: getattr(body, name)
            for name in PLAYER_PROFILE_FIELDS
            if name in body.model_fields_set
        },
        plan=plan,
    )
    if result.changed and result.character_player_profile_id is not None:
        record_change_log(
            connection,
            change_action_code="created" if result.created else "updated",
            schema_name="campaign",
            table_name="character_player_profiles",
            record_id=result.character_player_profile_id,
            entity_id=character_id,
            world_id=timeline_world_id(connection, access.timeline_id),
            actor_user_id=access.user_id,
            correlation_id=correlation_id,
            command_name=_EDIT_COMMAND,
            event_id=None,
            # Field codes and the new version: never text.
            changed_fields={
                "changed_field_names": list(result.changed_fields),
                "row_version": result.row_version,
            },
        )
    payload: dict[str, Any] = {
        "character_player_profile_id": (
            str(result.character_player_profile_id)
            if result.character_player_profile_id is not None
            else None
        ),
        "character_id": str(result.character_id),
        "row_version": result.row_version,
        "created": result.created,
        "changed": result.changed,
        "changed_fields": list(result.changed_fields),
    }
    response.status_code = 201 if result.created else 200
    # The receipt contract (plan 2.4): a replay repeats `changed_fields`, stored only as validated D13 field codes.
    codes = player_profile_receipt_codes(payload["changed_fields"])
    finish_campaign_idempotency(
        connection,
        idem,
        status_code=response.status_code,
        body=payload,
        validated_codes=None if codes is None else {"changed_fields": codes},
    )
    plan.finalize(connection)  # R01: the last statement of the request
    return payload
