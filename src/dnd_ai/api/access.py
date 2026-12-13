"""Request-scoped campaign-capability enforcement for API endpoints.

`dnd_ai.domain.access.resolve_access_context` already centralizes role,
character-relationship, and resource-grant resolution into one
`AccessContext`; this module is the thin FastAPI-specific wiring that turns
a path-supplied `campaign_id` plus the authenticated caller into that
context (or a mapped `ApiError`), so individual routers never re-derive the
same `security.*` joins or invent their own authorization shape.

A missing/non-authorizing membership and an unrecognized capability are
deliberately mapped differently, per `dnd_ai.api.errors.ForbiddenError`'s
own docstring ("prefer NotFoundError when revealing that a resource exists
at all would itself be a disclosure"): no active membership resolves to
`NotFoundError` (a non-member cannot distinguish "this campaign doesn't
exist" from "you have no access to it"), while an authenticated member who
simply lacks the required capability — membership itself is already not in
question — gets `ForbiddenError`.

`FOUNDRY_SYSTEM_AUTH_METHOD` (the legacy shared credential) is rejected
outright at the authentication boundary as of the Workstream 11R High-
severity correction below (`dnd_ai.api.auth.get_authenticated_user_id`
never resolves a principal for the `FoundrySystem` scheme any more) — no
principal of this `auth_method` can reach this module at all in practice.
This module carries no `allow_foundry_system` gate of its own any more
either (removed, not merely defaulted off, per the same correction): the
world-comparison check that gate used to additionally perform for an
opted-in route is retired along with it. `dnd_ai.domain.access.
FOUNDRY_SYSTEM_AUTH_METHOD`/`resolve_foundry_system_principal`/`hash_
foundry_system_key` remain defined in the domain layer (deliberately not
deleted, matching the historical schema columns they read — see the
Workstream 11R Finding-2 verification record for the full account of why
this legacy path is retired rather than kept operable behind a
compatibility window), but nothing in this API layer ever calls them.

`allow_foundry_access` (Phase 11R workstream C) gates `FOUNDRY_ACCESS_
AUTH_METHOD` — the paired-device credential's runtime principal, and,
after `FOUNDRY_SYSTEM_AUTH_METHOD`'s retirement, the *only* Foundry-
adapter credential this module recognizes at all. A `security.foundry_
connections` row is paired for exactly one campaign (never "one world, any
campaign in it"), so the resolved principal already carries the
authoritative `campaign_id` itself — this gate compares it directly to the
route's own path `campaign_id` rather than deriving and comparing a world.
A mismatch is rejected identically (`NotFoundError`, non-disclosing). A
route whose own path or body additionally names an `external_system_id`
(`map_external_identifier_endpoint`, `sync_state_endpoint`, `apply_
foundry_combat_sync_endpoint`) must also call `dnd_ai.domain.access.
assert_foundry_system_matches` once it has the resolved `AccessContext.
principal` in hand — that is a per-request check this module cannot
perform generically, since which request field carries `external_system_
id` varies by route; the function itself still handles both Foundry
auth methods uniformly, even though only one is reachable in practice now.

`foundry_scope` (Workstream 11R High-severity finding: Foundry scopes were
persisted on `granted_scopes` at pairing time but never enforced — every
`allow_foundry_access=True` route was reachable by any paired connection
regardless of what scopes it actually held) is `allow_foundry_access`'s
required companion: a route that sets `allow_foundry_access=True` must
also name exactly one scope from `dnd_ai.domain.foundry_pairing.
FOUNDRY_SCOPES` — enforced by a `ValueError` raised the moment `require_
campaign_capability(...)` itself is called (at module-import/route-
registration time, not per-request), so a route added with `allow_foundry_
access=True` and no `foundry_scope` fails the application's own startup
rather than silently granting unscoped access the first time a Foundry
request happens to hit it. Symmetrically, supplying `foundry_scope`
without `allow_foundry_access=True`, or naming a scope outside the closed
`FOUNDRY_SCOPES` vocabulary, is also a startup-time `ValueError` — there is
no code path where a scope declaration can exist without being both valid
and actually enforced. At request time, a `FOUNDRY_ACCESS_AUTH_METHOD`
principal whose own `foundry_scopes` (resolved fresh on every request by
`dnd_ai.domain.foundry_pairing.resolve_foundry_access_principal` — never
cached) does not contain the route's declared `foundry_scope` is rejected
with the identical `ForbiddenError` an insufficient application capability
already produces below — scope is an *additional* restriction layered on
top of the ordinary campaign-capability check, never a substitute for it;
both must pass.

`resolve_party_perspective()` and `resolve_character_view_tier()` below
are this module's resource-scoped resolvers: not "does this caller have a
campaign-wide capability" but "is this caller authorized to view fictional
knowledge through a specific party's eyes" or "...at a specific character's
full detail." Both are materially different, resource-scoped questions a
bare campaign-wide capability (or, for the former, a bare
`campaign.campaign_parties` association) cannot answer on its own — see
each function's own docstring. `resolve_party_perspective`'s docstring
also records the vulnerability it closes (a same-campaign member supplying
any other party's UUID and reading that party's hidden knowledge, since
party membership in a campaign says nothing about which *human* is
entitled to see through that party's eyes; docs/architecture/
DATABASE_MODEL.md §15's own words: "A fact known by a character is exposed
to a user only when that user has the appropriate character relationship
and capability for the requested perspective").
"""

import dataclasses
import uuid
from collections.abc import Callable
from typing import Annotated, Literal

from fastapi import Depends, Request
from pydantic import BaseModel
from sqlalchemy import Connection, text

from dnd_ai.commands._shared import validate_campaign_party
from dnd_ai.domain.access import (
    FOUNDRY_ACCESS_AUTH_METHOD,
    AccessContext,
    AuthenticatedPrincipal,
    AuthoritySnapshot,
    resolve_access_context,
)
from dnd_ai.domain.authoring import WorldAuthorityRequiredError
from dnd_ai.domain.authoring_responsibility import READ_PRIVATE, never_published
from dnd_ai.domain.authorization import Requirement
from dnd_ai.domain.authorization_requirements import judged_requirement
from dnd_ai.domain.entity_lifecycle import APPROVE, ARCHIVE, PUBLISH, REJECT, RESTORE, SUPERSEDE
from dnd_ai.domain.errors import DomainAuthorizationError
from dnd_ai.domain.foundry_pairing import FOUNDRY_SCOPES
from dnd_ai.domain.public_profiles import may_read_released_profile
from dnd_ai.domain.record_authoring import (
    NO_AUTHORING,
    PER_CHARACTER_TYPES,
    RecordAuthoring,
    per_character_authoring,
    record_authoring,
    restrict_view_actions,
)
from dnd_ai.queries.character_authoring import character_allowed_actions, player_character_facts
from dnd_ai.queries.party_membership_period import (
    CURRENT_PARTY_MEMBERSHIP_SQL,
    MembershipClock,
    membership_clock_params,
    resolve_membership_clock,
)
from dnd_ai.queries.world_authority import resolve_world_authority

from ._shared import timeline_world_id
from .auth import get_authenticated_user_id
from .deps import get_connection
from .errors import ForbiddenError, NotFoundError
from .r01_route_plans import open_request_plan


def require_world_capability_for_campaign(
    connection: Connection, *, access: AccessContext, world_capability: str
) -> None:
    """Require `world_capability` on the world of the campaign `access` was
    resolved for (decision D6), raising 403 `world_authority_required` otherwise.
    The caller has already established campaign authority."""
    authority = resolve_world_authority(
        connection,
        user_id=access.user_id,
        world_id=timeline_world_id(connection, access.timeline_id),
    )
    if authority is None or not authority.has_capability(world_capability):
        raise WorldAuthorityRequiredError(
            f"user {access.user_id} lacks {world_capability} on the campaign's world"
        )


@dataclasses.dataclass(frozen=True)
class FoundryRouteFacts:
    """The facts of a Foundry-authenticated request that a route requirement judges (plan S4b-4): the
    campaign in the route, the campaign the credential is bound to, the scope the route requires and the
    scopes the credential was granted. All are read from the authenticated principal at the start of the
    request and are immutable."""

    route_campaign_id: uuid.UUID
    bound_campaign_id: uuid.UUID | None
    route_scope: str
    granted_scopes: frozenset[str]


def route_capability_requirement(
    *,
    capability_code: str,
    allow_archived_campaign: bool,
    world_capability: str | None,
    world_id: uuid.UUID | None,
    denied_character_id: uuid.UUID | None = None,
    actor_user_id: uuid.UUID,
    foundry: FoundryRouteFacts | None = None,
) -> Requirement:
    """The route dependency's own decision (campaign capability, campaign lifecycle and, when
    declared, the world capability) as a requirement for the plan's final check (R01 plan 6.5, rule
    1b). It raises what the dependency raises at the start of the request: 404 for no access or an
    archived campaign, 403 for a missing capability, 403 `world_authority_required` for a missing world
    capability.

    `foundry` (slice S4b-4): for a request authenticated by a Foundry access token on a route that
    accepts one, the credential's campaign binding (404 when it names another campaign) and the
    route's scope (403 when the token's granted scopes lack it), judged in the dependency's own order,
    after the campaign's existence and lifecycle and before the capability. They are facts of the
    authenticated principal, captured at the start of the request. They are not database inputs of
    the final statement: explicit device or connection revocation follows plan section 2.1's
    recommended decision (judged at the start of the request) and natural token expiry is excluded by
    R-D3."""

    def decide(snapshot: AuthoritySnapshot) -> BaseException | None:
        access = snapshot.access
        if access is None:
            return NotFoundError()
        if not allow_archived_campaign and access.campaign_lifecycle_status in (
            "archived",
            "deleted",
        ):
            return NotFoundError()
        if foundry is not None:
            if foundry.route_campaign_id != foundry.bound_campaign_id:
                return NotFoundError()
            if foundry.route_scope not in foundry.granted_scopes:
                return ForbiddenError()
        if not access.has_capability(capability_code):
            return ForbiddenError()
        if denied_character_id is not None and access.denies_whole_character(denied_character_id):
            return NotFoundError()
        if world_capability is not None:
            authority = snapshot.world_authority
            if authority is None or not authority.has_capability(world_capability):
                return WorldAuthorityRequiredError(
                    f"user {actor_user_id} lacks {world_capability} on the campaign's world"
                )
        return None

    name = f"route.{capability_code}" if foundry is None else f"route.{capability_code}.foundry"
    return judged_requirement(name, decide, world_id=world_id if world_capability else None)


def active_account_requirement() -> Requirement:
    """R01 E3-D5: the caller's account must be `active` at the final check. An inactive (or vanished) account gets the
    non-disclosing 404 the route gives a caller with no access. Opt-in: the snapshot reads the account lifecycle only
    when a requirement declares it, and takes no row lock. Judged fresh per transaction: build one per plan."""

    def decide(snapshot: AuthoritySnapshot) -> BaseException | None:
        if snapshot.account_active is not True:
            return NotFoundError()
        return None

    return judged_requirement("account.active", decide, account=True)


#: The review side of a record (`RecordAuthoring.can_review`): the actions that need `world.canon.review` by stewardship.
REVIEW_ACTIONS = frozenset({APPROVE, REJECT, PUBLISH, SUPERSEDE, ARCHIVE, RESTORE})


class RecordAuthoringResponse(BaseModel):
    """The per-record eligibility fields every record read model carries
    (`dnd_ai.domain.record_authoring.RecordAuthoring`)."""

    campaign_originated: bool
    can_read_private: bool
    can_edit: bool
    can_review: bool


def record_authoring_response(
    connection: Connection,
    *,
    access: AccessContext,
    entity_type_code: str,
    entity_id: uuid.UUID | None = None,
) -> RecordAuthoringResponse:
    return RecordAuthoringResponse(
        **resolve_record_authoring(
            connection, access=access, entity_type_code=entity_type_code, entity_id=entity_id
        ).as_json()
    )


def _character_actions(
    connection: Connection, *, access: AccessContext, character_id: uuid.UUID
) -> frozenset[str] | None:
    """The actions the caller holds on a player character through this campaign (P15-C13-S02-T03), or `None` when the
    id is not a player character of the campaign's world. The caller holds campaign `canon.edit`."""
    world_id = timeline_world_id(connection, access.timeline_id)
    facts = player_character_facts(connection, world_id=world_id, character_id=character_id)
    if facts is None:
        return None
    return character_allowed_actions(
        connection,
        user_id=access.user_id,
        campaign_id=access.campaign_id,
        world_id=world_id,
        facts=facts,
    )


def resolve_record_authoring(
    connection: Connection,
    *,
    access: AccessContext,
    entity_type_code: str,
    entity_id: uuid.UUID | None = None,
) -> RecordAuthoring:
    """What the caller may do to a record of `entity_type_code` in the campaign's world: the
    per-record eligibility fields of the read models (`dnd_ai.domain.record_authoring`). It uses
    the same resolver the commands use (`resolve_world_authority`), so a flag and its command
    cannot disagree about a role. A caller without campaign `canon.edit` holds nothing and costs
    no query; the command or endpoint still re-checks under its own lock.

    A player character is resolved per character (P15-C13-S02-T03) when `entity_id` is given: its
    flags differ between characters of the same type. Without an id it is judged as stewardship
    only, the narrowest result."""
    if not access.has_capability("canon.edit"):
        return NO_AUTHORING
    if entity_type_code in PER_CHARACTER_TYPES and entity_id is not None:
        actions = _character_actions(connection, access=access, character_id=entity_id)
        if actions is None:
            return NO_AUTHORING
        world_id = timeline_world_id(connection, access.timeline_id)
        facts = player_character_facts(connection, world_id=world_id, character_id=entity_id)
        return per_character_authoring(
            campaign_originated=facts is not None
            and facts.origin_campaign_id == access.campaign_id
            and never_published(facts.canon_status),
            actions=actions,
            read_private=READ_PRIVATE,
            review_actions=REVIEW_ACTIONS,
        )
    return record_authoring(
        entity_type_code=entity_type_code,
        has_campaign_canon_edit=True,
        authority=resolve_world_authority(
            connection,
            user_id=access.user_id,
            world_id=timeline_world_id(connection, access.timeline_id),
        ),
    )


def restrict_authoring_view[T](connection: Connection, *, access: AccessContext, body: T) -> T:
    """An authoring read of a shared definition, with only the actions this caller holds on the
    world (see `dnd_ai.domain.record_authoring.restrict_view_actions`)."""
    authoring = resolve_record_authoring(connection, access=access, entity_type_code="definition")
    return restrict_view_actions(body, authoring)  # type: ignore[return-value]


def can_create_definitions(connection: Connection, *, access: AccessContext) -> bool:
    """Whether the caller may create shared world definitions through this campaign: campaign
    `canon.edit` and the world Editor capability. The "can create" flag of the authoring option
    catalogs reports it, so a Reviewer, who can read the catalogs, is not offered a form the
    command would refuse. Campaign-originated records (player characters, item instances) need
    neither and keep their own flag."""
    return resolve_record_authoring(
        connection, access=access, entity_type_code="definition"
    ).can_edit


def _foundry_facts(
    principal: AuthenticatedPrincipal, campaign_id: uuid.UUID, foundry_scope: str | None
) -> FoundryRouteFacts | None:
    """The Foundry facts of this request's route requirement: none for any other authentication."""
    if principal.auth_method != FOUNDRY_ACCESS_AUTH_METHOD or foundry_scope is None:
        return None
    assert principal.foundry_scopes is not None  # guaranteed by AuthenticatedPrincipal
    return FoundryRouteFacts(
        route_campaign_id=campaign_id,
        bound_campaign_id=principal.campaign_id,
        route_scope=foundry_scope,
        granted_scopes=frozenset(principal.foundry_scopes),
    )


def require_campaign_capability(
    capability_code: str,
    *,
    allow_foundry_access: bool = False,
    foundry_scope: str | None = None,
    allow_archived_campaign: bool = False,
    world_capability: str | None = None,
    deny_whole_character: bool = False,
) -> Callable[[uuid.UUID, Request, AuthenticatedPrincipal, Connection], AccessContext]:
    """Returns a FastAPI dependency requiring `capability_code` (role- or
    character-relationship-derived, per `AccessContext.has_capability`) in
    the campaign named by the route's own `campaign_id` path parameter.

    Resolves access against the campaign's own pinned timeline only — never
    a caller-supplied timeline — matching `resolve_access_context`'s own
    scope rule; no route built on this dependency accepts a `timeline_id`
    from the request.

    `allow_archived_campaign` (Phase 14): by default a campaign whose
    lifecycle is `archived` or `deleted` does not authorize *any* route —
    it is a `NotFoundError`, indistinguishable from a campaign the caller has no
    access to, so archiving genuinely stops the campaign working (reads,
    commands, and Foundry-enabled routes alike). Only `GET .../settings` and
    `POST .../reactivate` pass `True`; a route-registry test pins that exact
    set. `pending`/`inactive` keep their existing behavior because only
    fixtures produce them.

    `world_capability` (docs/adr/0020-scoped-system-world-and-campaign-roles.md,
    D6) additionally requires that capability on the campaign's *world*, resolved
    for the caller in the same request. It is how a read of shared world canon's
    private side (drafts, GM-only prep, revisions, provenance, sources, the review
    queue) is limited to `world.canon.read_private` holders: a campaign GM with no
    world role keeps `canon.edit` for running their game but is refused with 403
    `world_authority_required` here. Campaign authority is checked first, so a
    non-member still gets the non-disclosing 404.

    `allow_foundry_access` (Phase 11R workstream C) gates whether a
    `FOUNDRY_ACCESS_AUTH_METHOD`-authenticated request may use this route at
    all, and, when `True`, additionally binds the authorization to the
    credential's own paired campaign — see this module's docstring
    ("`allow_foundry_access`") for the full design. `foundry_scope`
    (Workstream 11R High-severity finding) is required whenever
    `allow_foundry_access=True` — raises `ValueError` immediately, at call
    time, otherwise (see this module's docstring, "`foundry_scope`", for
    why this is a startup-time failure rather than a per-request one) — and
    must name a value from `dnd_ai.domain.foundry_pairing.FOUNDRY_SCOPES`;
    supplying it without `allow_foundry_access=True` is equally a
    `ValueError`, since a scope declaration with nothing to scope is as
    much a configuration mistake as a missing one. The returned
    `AccessContext` always carries the resolved `principal` (`dataclasses.
    replace`, since `resolve_access_context` itself only ever takes a bare
    `user_id`) so route code can still recover how the caller
    authenticated afterward.

    `deny_whole_character` is for the routes keyed by a `character_id` path parameter that play
    that character (ADR 0021 section 2.9): a whole-character deny answers the non-disclosing 404,
    after the capability check, and is judged again by the request's final check."""
    if allow_foundry_access and foundry_scope is None:
        raise ValueError(
            "require_campaign_capability(allow_foundry_access=True) requires foundry_scope "
            "to be set — see dnd_ai.api.access's own docstring ('foundry_scope')"
        )
    if foundry_scope is not None and not allow_foundry_access:
        raise ValueError(
            f"foundry_scope={foundry_scope!r} was supplied without allow_foundry_access=True — "
            "a scope declaration with nothing to scope is a configuration mistake"
        )
    if foundry_scope is not None and foundry_scope not in FOUNDRY_SCOPES:
        raise ValueError(
            f"foundry_scope={foundry_scope!r} is not in the closed FOUNDRY_SCOPES vocabulary "
            f"{sorted(FOUNDRY_SCOPES)!r}"
        )

    def _dependency(
        campaign_id: uuid.UUID,
        request: Request,
        principal: Annotated[AuthenticatedPrincipal, Depends(get_authenticated_user_id)],
        connection: Annotated[Connection, Depends(get_connection)],
    ) -> AccessContext:
        is_foundry_access = principal.auth_method == FOUNDRY_ACCESS_AUTH_METHOD
        if is_foundry_access and not allow_foundry_access:
            raise ForbiddenError()

        access = resolve_access_context(
            connection, user_id=principal.user_id, campaign_id=campaign_id
        )
        if access is None:
            raise NotFoundError()

        if not allow_archived_campaign and access.campaign_lifecycle_status in (
            "archived",
            "deleted",
        ):
            raise NotFoundError()

        if is_foundry_access and campaign_id != principal.campaign_id:
            # Indistinguishable from "no active membership" — a paired
            # connection for one campaign must not be able to learn that a
            # different campaign exists at all. Simpler than a world
            # lookup: the principal already carries the exact campaign it
            # was paired for, so no world derivation is needed.
            raise NotFoundError()

        if is_foundry_access:
            assert foundry_scope is not None  # guaranteed by the call-time validation above
            assert principal.foundry_scopes is not None  # guaranteed by AuthenticatedPrincipal
            if foundry_scope not in principal.foundry_scopes:
                # Same fixed, non-disclosing ForbiddenError an insufficient
                # application capability produces below — insufficient
                # scope and insufficient capability are indistinguishable
                # to the caller, exactly as intended.
                raise ForbiddenError()

        if not access.has_capability(capability_code):
            raise ForbiddenError()
        denied_character_id: uuid.UUID | None = None
        if deny_whole_character:
            try:
                denied_character_id = uuid.UUID(str(request.path_params["character_id"]))
            except ValueError:
                denied_character_id = None  # the route's own path validation answers 422
            if denied_character_id is not None and access.denies_whole_character(
                denied_character_id
            ):
                raise NotFoundError()
        if world_capability is not None:
            require_world_capability_for_campaign(
                connection, access=access, world_capability=world_capability
            )
        # R01 plan 6.5 rule 1b: a write route's plan opens here, and this decision becomes its first
        # requirement. A read opens none.
        plan = open_request_plan(
            request, connection, actor_user_id=principal.user_id, campaign_id=campaign_id
        )
        if plan is not None:
            plan.require(
                connection,
                route_capability_requirement(
                    capability_code=capability_code,
                    allow_archived_campaign=allow_archived_campaign,
                    world_capability=world_capability,
                    world_id=timeline_world_id(connection, access.timeline_id)
                    if world_capability is not None
                    else None,
                    actor_user_id=principal.user_id,
                    foundry=_foundry_facts(principal, campaign_id, foundry_scope),
                    denied_character_id=denied_character_id,
                ),
            )
        return dataclasses.replace(access, principal=principal)

    _dependency.allow_foundry_access = allow_foundry_access  # type: ignore[attr-defined]
    _dependency.foundry_scope = foundry_scope  # type: ignore[attr-defined]
    _dependency.allow_archived_campaign = allow_archived_campaign  # type: ignore[attr-defined]
    _dependency.world_capability = world_capability  # type: ignore[attr-defined]
    _dependency.deny_whole_character = deny_whole_character  # type: ignore[attr-defined]
    return _dependency


class PartyPerspectiveNotAuthorizedError(DomainAuthorizationError):
    """Raised by `resolve_party_perspective()` for any combination that
    does not prove the authenticated caller is entitled to view fictional
    knowledge through the requested party's eyes — a missing/foreign
    character-view capability, a `party_id` not associated with
    `campaign_id`, and a character not *currently* a member of that party
    all raise this identically, so a caller can never learn which case
    applied (docs/architecture/DATABASE_MODEL.md §19.7's "prefer NotFound
    when existence itself is a disclosure" rule — the same reasoning
    `dnd_ai.commands._shared.PartyNotInCampaignError`/
    `SessionNotInCampaignError` and `dnd_ai.commands.encounters.
    EncounterNotFoundError` already apply to their own resource-scoped
    checks). The supplied character/party ids are included only in the
    constructor's `detail` argument (`str(self)`), never in
    `safe_message`."""


def resolve_party_perspective(
    connection: Connection,
    *,
    access: AccessContext,
    campaign_id: uuid.UUID,
    character_id: uuid.UUID | None,
    party_id: uuid.UUID | None,
    capability_code: str = "character.view_knowledge",
    membership_clock: MembershipClock | None = None,
) -> uuid.UUID | None:
    """Authorizes `party_id` as the specific party perspective a
    query may filter hidden knowledge through, or returns `None` — the safe
    default that limits a query to non-hidden content only — when no
    perspective was requested at all.

    A `campaign.campaign_parties` association is not, by itself, ever
    sufficient authorization for a non-GM party perspective (docs/
    architecture/DATABASE_MODEL.md §15: fictional party knowledge is not
    itself human authorization) — every other campaign member could
    otherwise supply any same-campaign party's UUID and read that party's
    hidden discoveries, regardless of whether they control, view, or have
    ever heard of any character in it. This function instead requires the
    caller to name a specific `character_id` and proves three independent
    things before trusting `party_id` for anything:

    1. the caller holds `capability_code` (default `character.view_knowledge`
       — the capability this codebase's own seed data names for exactly
       this purpose) for `character_id`, via `AccessContext.has_capability`
       — role capabilities, the caller's resolved
       `security.membership_character_relationships` row for this specific
       character, and any `security.resource_grants` allow/deny override
       for it, exactly as every other capability check in this codebase
       already resolves;
    2. `party_id` is actually associated with `campaign_id`
       (`dnd_ai.commands._shared.validate_campaign_party`);
    3. `character_id` is *currently* a member of `party_id` on the
       caller's own resolved timeline (`access.timeline_id`): a
       `campaign.party_memberships` row whose half-open `effective_period`
       contains the timeline's effective campaign clock (B1-DEF7a — join
       included, leave excluded, a future join not current). With no
       effective clock current membership is undetermined and nothing is
       accepted; an open end is never read as "current". `membership_clock`
       lets a request share one clock across several calls; it is resolved
       here when omitted. Membership stays timeline-scoped. A character may
       belong to several parties at once (the same table's own comment), so
       `party_id` is never derived/guessed from `character_id` alone — the
       caller must name both, and both must agree.

    Any failure among the three raises `PartyPerspectiveNotAuthorizedError`
    (a fixed, non-disclosing 404) rather than returning `None` — a caller
    who names a specific character/party pair that fails authorization
    gets an explicit rejection, not a silent downgrade to non-hidden
    content, so a genuine misconfiguration is never mistaken for "you
    simply didn't ask for a perspective." `character_id is None or
    party_id is None` (including only one supplied) is the only case
    treated as "no perspective requested" and returns `None` silently:
    with no character named, there is nothing to authorize, and silently
    ignoring an unpaired `party_id` is what keeps it from ever being
    trusted on its own (requirement 1 above) — it never reaches
    `validate_campaign_party` or the membership check at all.
    """
    if character_id is None or party_id is None:
        return None

    if access.denies_whole_character(character_id) or not access.has_capability(
        capability_code, character_id=character_id
    ):
        raise PartyPerspectiveNotAuthorizedError(
            f"user {access.user_id} lacks {capability_code!r} for character {character_id} "
            f"in campaign {campaign_id}"
        )

    validate_campaign_party(connection, campaign_id=campaign_id, party_id=party_id)

    clock = membership_clock or resolve_membership_clock(connection, timeline_id=access.timeline_id)
    current_membership = connection.execute(
        text(f"""
            SELECT 1 FROM campaign.party_memberships pm
            WHERE pm.timeline_id = :timeline
              AND pm.party_id = :party
              AND pm.member_entity_id = :character
              AND {CURRENT_PARTY_MEMBERSHIP_SQL}
        """),
        {
            "timeline": access.timeline_id,
            "party": party_id,
            "character": character_id,
            **membership_clock_params(clock),
        },
    ).scalar()
    if current_membership is None:
        raise PartyPerspectiveNotAuthorizedError(
            f"character {character_id} is not currently a member of party {party_id} "
            f"on timeline {access.timeline_id}" + ("" if clock.is_set else " (no effective clock)")
        )

    return party_id


class CharacterViewNotAuthorizedError(DomainAuthorizationError):
    """Raised by `resolve_character_view_tier()` when the caller holds
    neither `character.view_full` nor `character.view_summary` (nor
    `canon.edit`) for the named character — identical for a nonexistent
    character and one the caller genuinely has no relationship to, so a
    caller can never learn which case applied. The supplied character id is
    included only in the constructor's `detail` argument (`str(self)`),
    never in `safe_message`."""


def resolve_character_view_tier(access: AccessContext, *, character_id: uuid.UUID) -> bool:
    """Returns `True` if the caller may see a character's full mechanical
    detail (`character.view_full`, or `canon.edit` — a GM), `False` if only
    the summary tier (`character.view_summary`) applies. Raises
    `CharacterViewNotAuthorizedError` if neither capability is held for
    this specific `character_id` — checked via `AccessContext.
    has_capability`, so a role capability, the caller's own resolved
    `security.membership_character_relationships` row for this character,
    and any `security.resource_grants` override all apply exactly as they
    do for every other capability check in this codebase. Pure — resolves
    entirely from the already-loaded `AccessContext`, no database access,
    since (unlike `resolve_party_perspective`) there is no further fact
    about the fictional world to verify here.

    Every check below passes `character_id=character_id` — including the
    `canon.edit` one, even though role-derived `canon.edit` never needs a
    resource target to establish its own baseline
    (`AccessContext.has_capability`'s `baseline` is role-only when
    `character_id` is omitted). Omitting `character_id` on the `canon.edit`
    check would skip `has_capability`'s resource-grant lookup entirely — a
    `security.resource_grants` row explicitly denying `canon.edit` for this
    exact `character_id` (§19.6: "an explicit deny overrides an allow at
    the same or broader path") would then never be consulted at all, and a
    role-derived GM would see full detail regardless. Supplying
    `character_id` here costs nothing when no such grant exists (baseline
    still resolves from `role_capabilities` exactly as before) and closes
    that gap when one does."""
    if access.has_capability("canon.edit", character_id=character_id):
        return True
    if access.has_capability("character.view_full", character_id=character_id):
        return True
    if access.has_capability("character.view_summary", character_id=character_id):
        return False
    raise CharacterViewNotAuthorizedError(
        f"user {access.user_id} holds no character-view capability for character {character_id}"
    )


CharacterDetailTier = Literal["public_profile", "summary", "full"]


def resolve_character_detail_tier(
    access: AccessContext, *, character_id: uuid.UUID, allow_public_tier: bool = True
) -> CharacterDetailTier:
    """The tier of the character detail the caller is served (P03-A A4, plan section 12.2): `full`
    or `summary` exactly as `resolve_character_view_tier` decides; otherwise `public_profile` for a
    caller a live revelation reaches (`may_read_released_profile`, with no view tier held) when
    `allow_public_tier`; otherwise the fixed `CharacterViewNotAuthorizedError` (404). Pure, from the
    loaded `AccessContext`. `resolve_character_view_tier` itself is unchanged, so the sheet, builds,
    inventory and relationships keep gating on it."""
    try:
        return (
            "full" if resolve_character_view_tier(access, character_id=character_id) else "summary"
        )
    except CharacterViewNotAuthorizedError:
        if allow_public_tier and may_read_released_profile(
            access, character_id, holds_view_tier=False
        ):
            return "public_profile"
        raise


def is_foundry_access(access: AccessContext) -> bool:
    """Whether the request was authenticated with a paired Foundry credential."""
    return (
        access.principal is not None and access.principal.auth_method == FOUNDRY_ACCESS_AUTH_METHOD
    )


def can_open_character(access: AccessContext, character_id: uuid.UUID) -> bool:
    """Whether the character's detail answers 200 for this (portal) reader: some detail tier,
    including the public-profile tier a revelation confers, resolves. The one test every link
    producer uses, so a link and the page behind it agree. A paired Foundry credential is not served
    the public tier (plan section 12.3). No database: a live revelation implies a release in its
    campaign (D9-d), and if raw SQL broke that the page would fail closed with a 404."""
    try:
        resolve_character_detail_tier(
            access, character_id=character_id, allow_public_tier=not is_foundry_access(access)
        )
    except CharacterViewNotAuthorizedError:
        return False
    return True


InventoryAccess = Literal["full", "inventory_only", "none"]


def resolve_character_inventory_access(
    access: AccessContext, *, character_id: uuid.UUID
) -> InventoryAccess:
    """How much of a character's inventory the caller may read (CP-6 / DR-2). The one decision the
    inventory endpoint and `sections.inventory` share.

    - An entity-level `campaign.view` deny for the character removes the resource: `none`.
    - `canon.edit` for this character (a GM): `full`.
    - An explicit resource-grant deny of `character.view_inventory` wins over both relationship and
      grant sources of the two tiers below: `none`. It does not reach `canon.edit` above, which has
      its own deny.
    - `character.view_full`: `full` (the existing behaviour, unchanged).
    - `character.view_inventory`: `inventory_only` (the restricted projection; no sheet, no
      mutation, no control).
    - Otherwise `none`. `character.view_summary` alone grants no inventory.

    Pure, like `resolve_character_view_tier`: resolved from the loaded `AccessContext`."""
    if not access.has_capability("campaign.view", entity_id=character_id):
        return "none"
    if access.has_capability("canon.edit", character_id=character_id):
        return "full"
    if (
        access.grant_effects.get(("character_id", character_id), {}).get("character.view_inventory")
        == "deny"
    ):
        return "none"
    if access.has_capability("character.view_full", character_id=character_id):
        return "full"
    if access.has_capability("character.view_inventory", character_id=character_id):
        return "inventory_only"
    return "none"


# Categories whose records the World reader detail routes open for anyone who can discover them.
_OPENABLE_WORLD_CATEGORIES = frozenset({"location", "organization", "religion"})


def can_open_participant(access: AccessContext, category: str | None, entity_id: uuid.UUID) -> bool:
    """Whether a reader may follow a listed record to its own page: a location, organization or
    religion always opens; a character opens only where `can_open_character` passes (a view tier, or
    the public-profile tier a revelation confers), so discovering a character (`character.discover`)
    lists it without making it a link. Shared by every reader roster that names other records."""
    if category in _OPENABLE_WORLD_CATEGORIES:
        return True
    if category == "character":
        return can_open_character(access, entity_id)
    return False
