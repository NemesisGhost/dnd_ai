"""The GM's designation of self-manageable conditions (P15-C20-S02-T02; plan §4.1.3, C20-R11, C20-R12; ADR 0021 §2.5a).

A campaign's GM (campaign `canon.edit`, OD-10) designates which conditions a player who controls a character may
apply and remove. A designation is a campaign rule, not world state: no event is recorded, the route writes one audit
row per change, and a designation is history: ending it sets `ended_*`, a later designation is a new row.

Lock order: `lock_operation_scope` (the canon prefix), then the advisory transaction lock keyed
`campaign.self_manageable_condition:{campaign}:{condition}` (so two concurrent designations of one condition
serialize and the second finds the first's row), then the current row `FOR UPDATE`. A controller condition intent
reads the same row `FOR SHARE` after its own scope (`controller_character_state`), so an end that commits first
refuses the controller and a controller that holds the share lock makes the end wait. Ending a designation leaves the
conditions already applied in place (C20-R12).
"""

import uuid
from dataclasses import dataclass

from sqlalchemy import Connection, text

from dnd_ai.domain.authorization import AuthorizationPlan
from dnd_ai.domain.errors import SafeMessageError

from ._operations import lock_operation_scope
from .character_state import ConditionRulesetMismatchError

__all__ = [
    "SelfManageableConditionResult",
    "designate_self_manageable_condition",
    "end_self_manageable_condition_designation",
]


@dataclass(frozen=True)
class SelfManageableConditionResult:
    condition_id: uuid.UUID
    record_id: uuid.UUID | None
    world_id: uuid.UUID
    changed: bool


def _lock_designation(
    connection: Connection, *, campaign_id: uuid.UUID, condition_id: uuid.UUID
) -> uuid.UUID | None:
    """The advisory lock, then the campaign's current row for the condition `FOR UPDATE` (its id, or None)."""
    connection.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
        {"key": f"campaign.self_manageable_condition:{campaign_id}:{condition_id}"},
    )
    row = connection.execute(
        text("""
            SELECT campaign_self_manageable_condition_id
            FROM campaign.campaign_self_manageable_conditions
            WHERE campaign_id = :campaign AND condition_id = :condition AND ended_at IS NULL
            FOR UPDATE
        """),
        {"campaign": campaign_id, "condition": condition_id},
    ).scalar()
    return row if isinstance(row, uuid.UUID) else None


def designate_self_manageable_condition(
    connection: Connection,
    *,
    campaign_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    condition_id: uuid.UUID,
    plan: AuthorizationPlan,
) -> SelfManageableConditionResult:
    """Designates `condition_id` for the campaign. Already designated is `changed=False`. An unknown condition is the
    generic 400 `validation_failed`; one of another ruleset version than the campaign's pin is 400
    `condition_ruleset_mismatch` (the table's V1 trigger is only the backstop)."""
    scope = lock_operation_scope(
        connection, campaign_id=campaign_id, actor_user_id=actor_user_id, plan=plan
    )
    definition_version = connection.execute(
        text("SELECT ruleset_version_id FROM rules.conditions WHERE condition_id = :condition"),
        {"condition": condition_id},
    ).scalar()
    if definition_version is None:
        raise SafeMessageError(f"condition {condition_id} does not exist")
    pinned_version = connection.execute(
        text("SELECT ruleset_version_id FROM campaign.campaigns WHERE campaign_id = :campaign"),
        {"campaign": campaign_id},
    ).scalar()
    if definition_version != pinned_version:
        raise ConditionRulesetMismatchError(
            f"condition {condition_id} is not of campaign {campaign_id}'s ruleset version"
        )
    current = _lock_designation(connection, campaign_id=campaign_id, condition_id=condition_id)
    if current is not None:
        return SelfManageableConditionResult(
            condition_id=condition_id, record_id=current, world_id=scope.world_id, changed=False
        )
    inserted = connection.execute(
        text("""
            INSERT INTO campaign.campaign_self_manageable_conditions
                (campaign_id, condition_id, designated_by_user_id)
            VALUES (:campaign, :condition, :actor)
            RETURNING campaign_self_manageable_condition_id
        """),
        {"campaign": campaign_id, "condition": condition_id, "actor": actor_user_id},
    ).scalar_one()
    return SelfManageableConditionResult(
        condition_id=condition_id, record_id=inserted, world_id=scope.world_id, changed=True
    )


def end_self_manageable_condition_designation(
    connection: Connection,
    *,
    campaign_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    condition_id: uuid.UUID,
    plan: AuthorizationPlan,
) -> SelfManageableConditionResult:
    """Ends the campaign's current designation of `condition_id`. None current is `changed=False`. Conditions already
    applied stay applied (C20-R12); the row is kept as history."""
    scope = lock_operation_scope(
        connection, campaign_id=campaign_id, actor_user_id=actor_user_id, plan=plan
    )
    current = _lock_designation(connection, campaign_id=campaign_id, condition_id=condition_id)
    if current is None:
        return SelfManageableConditionResult(
            condition_id=condition_id, record_id=None, world_id=scope.world_id, changed=False
        )
    connection.execute(
        text("""
            UPDATE campaign.campaign_self_manageable_conditions
            SET ended_at = now(), ended_by_user_id = :actor
            WHERE campaign_self_manageable_condition_id = :row
        """),
        {"row": current, "actor": actor_user_id},
    )
    return SelfManageableConditionResult(
        condition_id=condition_id, record_id=current, world_id=scope.world_id, changed=True
    )
