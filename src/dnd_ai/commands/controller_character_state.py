"""The controller hit-point intents (P15-C20-S01-T02; plan §3.3-§3.5; ADR 0021 §2.8).

`controller_adjust_hit_points` and `controller_set_temporary_hit_points` are the two named intents a player who controls
a character uses. Each is the same three steps: the controller-operation scope (`lock_controller_operation_scope`,
which judges the rule afresh under its locks), the request clock (`controller_operation_time`), and then the
**unchanged** shared implementation the canonical GM command uses (`_adjust_hit_points_impl` and
`_set_temporary_hit_points_impl`). No canonical public wrapper, `lock_operation_scope` or `canon.edit` check is reached
from here, and the canonical commands and routes are not widened or given a capability parameter.

Semantics are those of the shared implementations: current hit points take a signed delta clamped to `0..maximum`
(an equal result is a no-op), temporary hit points are an exact set compared with the caller's expected value, a
missing state row is `character_state_not_initialized` after authorization, and nothing here writes a death, condition,
death-save or lifecycle change at 0. Damage never consumes temporary hit points (R3).
"""

import uuid

from sqlalchemy import Connection

from dnd_ai.domain.authorization import AuthorizationPlan
from dnd_ai.domain.controller_operations import (
    INTENT_ADJUST_CHARACTER_RESOURCE,
    INTENT_ADJUST_HIT_POINTS,
    INTENT_SET_TEMPORARY_HIT_POINTS,
)

from ._controller_operations import controller_operation_time, lock_controller_operation_scope
from .character_state import (
    AdjustCharacterResourceResult,
    AdjustHitPointsResult,
    SetTemporaryHitPointsResult,
    _adjust_character_resource_impl,
    _adjust_hit_points_impl,
    _set_temporary_hit_points_impl,
)

#: The allow-listed operation each intent performs (the codes of `CONTROLLER_OPERATIONS`).
ADJUST_OPERATION = "adjust_hit_points"
SET_TEMPORARY_OPERATION = "set_temporary_hit_points"
ADJUST_RESOURCE_OPERATION = "adjust_character_resource"

__all__ = [
    "ADJUST_OPERATION",
    "ADJUST_RESOURCE_OPERATION",
    "INTENT_ADJUST_CHARACTER_RESOURCE",
    "INTENT_ADJUST_HIT_POINTS",
    "INTENT_SET_TEMPORARY_HIT_POINTS",
    "SET_TEMPORARY_OPERATION",
    "controller_adjust_character_resource",
    "controller_adjust_hit_points",
    "controller_set_temporary_hit_points",
]


def controller_adjust_hit_points(
    connection: Connection,
    *,
    campaign_id: uuid.UUID,
    character_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    delta: int,
    session_id: uuid.UUID | None,
    details: str | None,
    plan: AuthorizationPlan,
) -> AdjustHitPointsResult:
    scope = lock_controller_operation_scope(
        connection,
        campaign_id=campaign_id,
        character_id=character_id,
        actor_user_id=actor_user_id,
        operation_code=ADJUST_OPERATION,
        plan=plan,
    )
    world_time_id = controller_operation_time(connection, scope)
    return _adjust_hit_points_impl(
        connection,
        timeline_id=scope.timeline_id,
        character_id=character_id,
        world_time_id=world_time_id,
        delta=delta,
        campaign_id=campaign_id,
        session_id=session_id,
        details=details,
        actor_user_id=actor_user_id,
    )


def controller_set_temporary_hit_points(
    connection: Connection,
    *,
    campaign_id: uuid.UUID,
    character_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    temporary_hit_points: int,
    expected_temporary_hit_points: int,
    session_id: uuid.UUID | None,
    details: str | None,
    plan: AuthorizationPlan,
) -> SetTemporaryHitPointsResult:
    scope = lock_controller_operation_scope(
        connection,
        campaign_id=campaign_id,
        character_id=character_id,
        actor_user_id=actor_user_id,
        operation_code=SET_TEMPORARY_OPERATION,
        plan=plan,
    )
    world_time_id = controller_operation_time(connection, scope)
    return _set_temporary_hit_points_impl(
        connection,
        timeline_id=scope.timeline_id,
        character_id=character_id,
        world_time_id=world_time_id,
        temporary_hit_points=temporary_hit_points,
        expected_temporary_hit_points=expected_temporary_hit_points,
        campaign_id=campaign_id,
        session_id=session_id,
        details=details,
        actor_user_id=actor_user_id,
    )


def controller_adjust_character_resource(
    connection: Connection,
    *,
    campaign_id: uuid.UUID,
    character_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    resource_definition_id: uuid.UUID,
    delta: int,
    session_id: uuid.UUID | None,
    details: str | None,
    plan: AuthorizationPlan,
) -> AdjustCharacterResourceResult:
    """Spend (negative) or recover (positive) a resource the campaign already tracks for the character (S02-T01).
    Bounds are enforced by the shared implementation under the row lock: an out-of-range result is refused, never
    clamped; an untracked resource, an unknown id and another version's definition are the identical 404."""
    scope = lock_controller_operation_scope(
        connection,
        campaign_id=campaign_id,
        character_id=character_id,
        actor_user_id=actor_user_id,
        operation_code=ADJUST_RESOURCE_OPERATION,
        plan=plan,
    )
    world_time_id = controller_operation_time(connection, scope)
    return _adjust_character_resource_impl(
        connection,
        timeline_id=scope.timeline_id,
        character_id=character_id,
        resource_definition_id=resource_definition_id,
        delta=delta,
        world_time_id=world_time_id,
        campaign_id=campaign_id,
        session_id=session_id,
        details=details,
        actor_user_id=actor_user_id,
    )
