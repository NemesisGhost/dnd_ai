"""Per-character authoring authority for player characters (P15-C13-S02-T03; ADR 0021 §4.2-§4.4, OD-C13-2, OD-C13-7).

The rule is `dnd_ai.domain.authoring_responsibility.decide_player_character_action`. This module resolves its facts and
turns it into an early check and R01 final-check requirements:

- **Facts.** The character's type and origin are immutable (entity-type-change protection; the origin row's immutability
  trigger, and it is removed only with its draft). Its canon status is read under the command's `FOR UPDATE` lock on the
  entity row, which every lifecycle transition and every delegation grant or revoke also takes, so it cannot change before
  commit. The live delegations (character, route campaign) are read under that same lock for the early check.
- **Final check.** The R01 snapshot reads the live delegations and the canon status again at `t_auth`
  (`AuthoritySnapshot.authoring_operations`, `authoring_subject_canon_status`), with the world authority, in its one
  statement. A revoked delegation therefore refuses at the final check, and so does a keyed replay after its key-lock wait.
- **Two requirements.** The route registers `character.authoring.<action>` before the idempotency lookup, judged at the
  final instant's canon status only (a replay writes nothing). The command registers `character.authoring.<action>.locked`
  after the entity lock, judged at **both** the status it locked and the final instant's
  (`dnd_ai.domain.authoring_responsibility.decide_across`): a later status can only narrow the decision, so a request's
  own write (a submit's `proposed`, a delete's missing row) never authorizes it.

Refusals keep today's non-disclosure: `DENY` is 403 `world_authority_required` (what a caller without the capability gets
for any id, known or not), `HIDDEN` is the not-found 404 (what a caller with it gets for an unknown id). A route whose
unknown id answers otherwise passes `unknown` (P15-C14-S01-T02: the build routes' 400 `build_character_invalid`).

**Reference visibility** (`REFERENCE_VISIBLE`, P15-C14-S01-T02) is the pseudo-action of a route that only needs the
character to be visible through the route campaign (the build list, activation, starting state): the reference-mode rule
of `dnd_ai.queries.pc_visibility` over the same facts. A published character is visible; otherwise the private-read
decision applies. Either refusal is the route's unknown-id answer, as the in-statement gate gives one answer.
"""

import uuid
from collections.abc import Callable

from sqlalchemy import Connection

from dnd_ai.domain.access import AuthoritySnapshot
from dnd_ai.domain.authoring import WorldAuthorityRequiredError
from dnd_ai.domain.authoring_responsibility import (
    READ_PRIVATE,
    Decision,
    decide_across,
    decide_player_character_action,
)
from dnd_ai.domain.authorization import AuthorizationPlan, Requirement
from dnd_ai.domain.authorization_requirements import judged_requirement
from dnd_ai.queries.character_authoring import CharacterFacts, live_operations, world_capabilities
from dnd_ai.queries.pc_visibility import REFERENCE_VISIBLE_CANON_STATUSES
from dnd_ai.queries.world_authority import resolve_world_authority

from ._content import EntityNotFoundError

REFERENCE_VISIBLE = "reference_visible"
"""The character is visible through the route campaign (module docstring). Not an authoring action."""

#: The route's answer for an unknown id, given the character id.
Unknown = Callable[[uuid.UUID], BaseException]


def _decide(
    action: str,
    *,
    campaign_id: uuid.UUID,
    world_capabilities: frozenset[str],
    live_operations: frozenset[str],
    origin_campaign_id: uuid.UUID | None,
    statuses: tuple[str | None, ...],
) -> Decision:
    if action != REFERENCE_VISIBLE:
        return decide_across(
            action,
            route_campaign_id=campaign_id,
            world_capabilities=world_capabilities,
            live_operations=live_operations,
            origin_campaign_id=origin_campaign_id,
            statuses=statuses,
        )
    for status in statuses:
        if status in REFERENCE_VISIBLE_CANON_STATUSES:
            continue
        decision = decide_player_character_action(
            READ_PRIVATE,
            route_campaign_id=campaign_id,
            world_capabilities=world_capabilities,
            live_operations=live_operations,
            origin_campaign_id=origin_campaign_id,
            canon_status=status,
        )
        if decision is not Decision.ALLOW:
            return decision
    return Decision.ALLOW


def _refusal(
    decision: Decision, *, action: str, character_id: uuid.UUID, unknown: Unknown | None = None
) -> BaseException | None:
    if decision is Decision.ALLOW:
        return None
    if decision is Decision.HIDDEN or action == REFERENCE_VISIBLE:
        if unknown is not None:
            return unknown(character_id)
        return EntityNotFoundError(f"entity {character_id} is not visible to this campaign")
    return WorldAuthorityRequiredError(f"no authority for {action} on character {character_id}")


def character_requirement(
    *,
    action: str,
    campaign_id: uuid.UUID,
    world_id: uuid.UUID,
    facts: CharacterFacts,
    locked: bool,
    unknown: Unknown | None = None,
) -> Requirement:
    """The final-check requirement for `action` on the character. `locked`: also judged at `facts.canon_status` (the
    status the command locked); otherwise at the final instant's status only (the route's, before the idempotency
    lookup)."""

    def decide(snapshot: AuthoritySnapshot) -> BaseException | None:
        if snapshot.authoring_subject_id != facts.character_id:
            return RuntimeError("the final snapshot does not carry the authoring subject")
        statuses: tuple[str | None, ...] = (snapshot.authoring_subject_canon_status,)
        if locked:
            statuses = (facts.canon_status, snapshot.authoring_subject_canon_status)
        decision = _decide(
            action,
            campaign_id=campaign_id,
            world_capabilities=world_capabilities(snapshot.world_authority),
            live_operations=snapshot.authoring_operations or frozenset(),
            origin_campaign_id=facts.origin_campaign_id,
            statuses=statuses,
        )
        return _refusal(decision, action=action, character_id=facts.character_id, unknown=unknown)

    return judged_requirement(
        f"character.authoring.{action}" + (".locked" if locked else ""),
        decide,
        world_id=world_id,
        authoring_subject=facts.character_id,
    )


def _register(plan: object, connection: Connection, requirement: Requirement) -> None:
    if isinstance(plan, AuthorizationPlan) and requirement.name not in {
        r.name for r in plan.requirements
    }:
        plan.require(connection, requirement)


def register_route_character_requirement(
    connection: Connection,
    *,
    plan: AuthorizationPlan,
    action: str,
    campaign_id: uuid.UUID,
    world_id: uuid.UUID,
    facts: CharacterFacts,
    unknown: Unknown | None = None,
) -> None:
    """The route's requirement, registered before the idempotency lookup (R01 plan 6.6, R-D4). No row lock."""
    _register(
        plan,
        connection,
        character_requirement(
            action=action,
            campaign_id=campaign_id,
            world_id=world_id,
            facts=facts,
            locked=False,
            unknown=unknown,
        ),
    )


def require_character_action(
    connection: Connection,
    plan: object,
    *,
    action: str,
    campaign_id: uuid.UUID,
    world_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    facts: CharacterFacts,
    unknown: Unknown | None = None,
) -> None:
    """The command's early check, under the entity lock the caller holds (`facts.canon_status` is the locked status)
    and the world `FOR SHARE` the authoring scope holds; then the locked requirement is registered for the final
    check. Raises the decision's refusal."""
    decision = _decide(
        action,
        campaign_id=campaign_id,
        world_capabilities=world_capabilities(
            resolve_world_authority(connection, user_id=actor_user_id, world_id=world_id)
        ),
        live_operations=live_operations(
            connection, character_id=facts.character_id, campaign_id=campaign_id
        ),
        origin_campaign_id=facts.origin_campaign_id,
        statuses=(facts.canon_status,),
    )
    refusal = _refusal(decision, action=action, character_id=facts.character_id, unknown=unknown)
    if refusal is not None:
        raise refusal
    _register(
        plan,
        connection,
        character_requirement(
            action=action,
            campaign_id=campaign_id,
            world_id=world_id,
            facts=facts,
            locked=True,
            unknown=unknown,
        ),
    )
