"""The controller-operation scope (P15-C20-S01-T02; plan §3.2, §3.4; ADR 0021 §2.8).

`lock_controller_operation_scope` is the lock-and-judge step of every controller intent, in this order and no other:

1. `lock_campaign_actor_prefix`: the world `FOR SHARE`, the caller's role rows, membership and account, the plan's
   campaign evidence, the campaign `FOR KEY SHARE` and the lifecycle checks. It requires no capability.
2. The character's `core.entities` row `FOR SHARE`; a character outside the campaign's world, or not a character, is
   the non-disclosing 404.
3. The caller's live assignment rows for the character in the route campaign `FOR SHARE`, in id order. C11's revocation
   and replacement writers take these rows `FOR UPDATE` after the entity row, so they serialize against the operation
   here: a revocation that holds them first makes this wait and then judge without the assignment; one that arrives
   later waits for the operation's commit.
4. A **fresh** `resolve_access_context`, never one resolved before the waits above.
5. The rule (`controller_operation_refusal`) judged on that context, raised on refusal and registered once as a named
   requirement of the request's `AuthorizationPlan`, so the plan's final check judges it again over a fresh snapshot.
6. The canon-and-active lifecycle check C12's controller edit applies (a draft, archived or non-canon character is
   refused as it is there).

The state row is locked afterwards, `FOR UPDATE`, by the shared implementation. `lock_operation_scope` is never
called (it requires `canon.edit`), and `lock_controller_profile_scope` is not refactored onto this scope (plan R8).

`controller_operation_time` is the request clock (§3.4): the campaign's effective clock, resolved once after the scope.
"""

import uuid
from dataclasses import dataclass

from sqlalchemy import Connection, text

from dnd_ai.domain.access import AccessContext, AuthoritySnapshot, resolve_access_context
from dnd_ai.domain.authoring import CampaignNotAuthorizedError, StaleWriteError
from dnd_ai.domain.authorization import AuthorizationPlan, Requirement
from dnd_ai.domain.authorization_requirements import judged_requirement
from dnd_ai.domain.controller_operations import (
    ControllerClockRequiredError,
    controller_operation_refusal,
)
from dnd_ai.queries.campaign_clock import resolve_effective_clock

from ._content import lock_campaign_actor_prefix
from .character_public_profile import _character_row, _require_canon_and_active


@dataclass(frozen=True)
class ControllerOperationScope:
    world_id: uuid.UUID
    timeline_id: uuid.UUID
    access: AccessContext


def controller_operation_requirement(
    actor_user_id: uuid.UUID, character_id: uuid.UUID, operation_code: str
) -> Requirement:
    """The rule as a requirement of the request's `AuthorizationPlan`, judged over the fresh final snapshot (which
    carries the caller's in-effect assignments and grant denies). It reads no table the controller commands write."""

    def decide(snapshot: AuthoritySnapshot) -> BaseException | None:
        access = snapshot.access
        if access is None:
            return CampaignNotAuthorizedError(f"user {actor_user_id} has no access")
        return controller_operation_refusal(access, character_id, operation_code)

    return judged_requirement(f"controller_operation.{operation_code}", decide)


def require_may_operate(
    connection: Connection,
    *,
    access: AccessContext,
    character_id: uuid.UUID,
    operation_code: str,
    plan: AuthorizationPlan,
) -> None:
    """The route's pre-check and the scope's fresh re-judgement: raise the rule's refusal, otherwise register the
    decision with `plan` for the final check (once). Run before the idempotency lookup, so a caller who lost control
    cannot replay a stored receipt."""
    refusal = controller_operation_refusal(access, character_id, operation_code)
    if refusal is not None:
        raise refusal
    requirement = controller_operation_requirement(access.user_id, character_id, operation_code)
    if requirement.name not in {registered.name for registered in plan.requirements}:
        plan.require(connection, requirement)


def lock_controller_operation_scope(
    connection: Connection,
    *,
    campaign_id: uuid.UUID,
    character_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    operation_code: str,
    plan: AuthorizationPlan,
) -> ControllerOperationScope:
    """Lock and re-authorize one controller operation (plan §3.2). Requires no `canon.edit`."""
    world_id = lock_campaign_actor_prefix(
        connection, campaign_id=campaign_id, actor_user_id=actor_user_id, plan=plan
    )
    character = _character_row(
        connection, world_id=world_id, character_id=character_id, lock_clause="FOR SHARE"
    )
    membership_id = connection.execute(
        text("""
            SELECT campaign_membership_id FROM security.campaign_memberships
            WHERE campaign_id = :c AND user_id = :u AND ended_at IS NULL
        """),
        {"c": campaign_id, "u": actor_user_id},
    ).scalar()
    if membership_id is not None:
        connection.execute(
            text("""
                SELECT membership_character_relationship_id
                FROM security.membership_character_relationships
                WHERE campaign_membership_id = :m AND character_id = :ch
                  AND campaign_id = :c AND is_control_assignment AND revoked_at IS NULL
                ORDER BY membership_character_relationship_id
                FOR SHARE
            """),
            {"m": membership_id, "ch": character_id, "c": campaign_id},
        ).all()
    # A fresh context, never one resolved before the waits (ADR 0021 section 2.8).
    access = resolve_access_context(connection, user_id=actor_user_id, campaign_id=campaign_id)
    if access is None:
        raise CampaignNotAuthorizedError(f"user {actor_user_id} has no access to {campaign_id}")
    require_may_operate(
        connection,
        access=access,
        character_id=character_id,
        operation_code=operation_code,
        plan=plan,
    )
    _require_canon_and_active(character, character_id)
    return ControllerOperationScope(
        world_id=world_id, timeline_id=access.timeline_id, access=access
    )


def controller_operation_time(connection: Connection, scope: ControllerOperationScope) -> uuid.UUID:
    """The world time a controller event is recorded at (plan §3.4, R1): the route campaign's effective clock, branch
    fallback included, resolved once after the scope. No clock is `ControllerClockRequiredError` (409 `clock_required`).
    A clock whose sort key differs from the one the authority decision was judged at has moved since: `StaleWriteError`
    (409 `stale_write`), nothing written, and a retry judges afresh. A clock change committed after the final statement
    does not retract a committed write (the C12 R-D1 residual, documented, not tested)."""
    effective = resolve_effective_clock(connection, timeline_id=scope.timeline_id)
    if effective is None:
        raise ControllerClockRequiredError("the campaign clock is not set")
    if effective.sort_key != scope.access.control_clock_key:
        raise StaleWriteError("the campaign clock moved after the authority decision")
    return effective.world_time_id
