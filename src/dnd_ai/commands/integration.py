"""RegisterExternalSystem, MapExternalIdentifier, and
ApplyFoundryCombatSync — the adapter-facing command contract an external
system (FoundryVTT, Discord, or otherwise) calls to synchronize state, per
docs/PLAN.md Phase 9's replanned scope: the database model and command
layer an adapter will call once a live API exists (Phase 10), proven here
without one.

apply_foundry_combat_sync is the concrete proof of the exit criterion this
phase can make without a deployable: an inbound sync job drives the *same*
combat-resolution logic dnd_ai.commands.encounters.resolve_combat_turn()
uses — never a raw table write.

Transaction design (revised twice during Phase 9 review, before this PR
merged — docs/delivery/history.md records both correction passes): the
domain mutation and its successful completion bookkeeping commit or roll
back together, via dnd_ai.commands.encounters._resolve_combat_turn_impl()
— the composable form of resolve_combat_turn() that runs on a
caller-supplied Connection instead of opening its own. This closes a gap
the first version of this module had: calling the public
resolve_combat_turn() (which commits on its own) and then
_complete_sync_job() as a second, separate transaction meant a failure
completing the sync job left the combat mutation committed while the job
stayed stuck 'in_progress' forever — silently breaking the exactly-once
contract this module exists to provide. There are exactly three
transactions per call, never two overlapping in a way that could leave
that inconsistency behind — and, since the second correction pass below,
all three run sequentially on the *same* connection that holds the
advisory lock, rather than each opening its own pooled connection:

1. Claim: read or create the sync_jobs row (its own transaction, always
   committed before any domain work starts, so a job that never gets past
   this point simply never existed rather than being left half-formed).
2. Work: the domain mutation (_resolve_combat_turn_impl) and
   _complete_sync_job() together, in one transaction. Either both commit —
   combat turn, action, event, HP change, the successful delivery attempt,
   and the sync_state upsert all become visible at once — or a raised
   exception rolls back every one of them, leaving the job exactly as the
   claim step left it (still 'in_progress').
3. Fail (only reached if step 2 raised): a separate transaction marks the
   already-persisted job 'failed' and logs a failed delivery attempt. This
   step never overlaps with step 2 — by construction, the try/except below
   only enters it once step 2 has already fully rolled back.

Idempotency and concurrency: external adapters redeliver at least once, so
external_operation_id is a required, caller-supplied idempotency key.
apply_foundry_combat_sync() holds a session-scoped Postgres advisory lock
keyed on (external_system_id, external_operation_id) for its entire
duration, across all three steps above — a genuinely concurrent second
caller for the *same* operation blocks at lock acquisition until the first
caller has reached a terminal sync_jobs.status, then observes that
terminal row and replays its result instead of doing any of the three
steps itself.

Single-connection design (added in the second correction pass, closing a
connection-pool deadlock the first version of this fix had): steps 1-3
above each open their transaction with `lock_connection.begin()` — an
explicit transaction on the *same* Connection object that holds the
advisory lock — rather than `engine.begin()`, which would check out a
second, independent connection from the pool. The earlier design held the
lock connection idle while steps 1-3 each borrowed a fresh pooled
connection to do their work; under a small pool (in the extreme,
pool_size=1), a caller waiting on the advisory lock could exhaust the
pool's remaining connections, leaving the lock holder itself unable to
obtain a connection for its own steps 1-3 and deadlocking permanently.
Because everything now runs on lock_connection, one call to
apply_foundry_combat_sync() never needs more than a single pooled
connection for its entire duration, no matter how many callers are
waiting on the same or different operation ids — see
test_a_small_pool_does_not_deadlock_a_single_call and
test_two_operations_on_the_same_target_do_not_starve_a_small_pool in
tests/scenario/test_foundry_sync_commands.py.

Two *different* operation ids racing for the *same* target (e.g. two
Foundry combat turns in the same encounter, submitted back to back) are
not serialized by the advisory lock — each acquires its own lock key and
runs step 2 concurrently with the other. What must not race is their
shared integration.sync_state row: _complete_sync_job() upserts it with a
single atomic `INSERT ... ON CONFLICT ... DO UPDATE` against whichever of
sync_state's two partial unique indexes matches the target actually set,
so Postgres itself serializes the two writers at the row level (the second
blocks on the first's row lock until it commits, then applies its own
update) — see _complete_sync_job()'s own docstring. The prior
SELECT-then-INSERT shape raced exactly here: both writers could observe no
existing row and both attempt an INSERT, the loser violating the unique
index *after* its own domain mutation had already committed in the old
two-transaction design — a problem this revision closes from both sides
(atomic upsert, and the mutation/completion no longer split across
transactions in the first place).

Replay, conflict, and retry: the check comparing a replay's payload
against the payload originally recorded for that external_operation_id
always runs first, before anything else — a reused operation id with a
*different* canonical payload is a ConflictingSyncPayloadError regardless
of whether the original attempt completed, failed, or crashed
mid-flight; there is no path that silently retries with new arguments
under an old operation id. Only once the payload matches does status
decide what happens next: 'completed' reconstructs and returns the
original ResolveCombatTurnResult without re-executing anything; 'failed'
or a crash-orphaned 'in_progress' (the advisory lock does not survive a
session dying before it releases) retries under the same sync_jobs row,
logging an additional integration.delivery_attempts row rather than a new
job.

HTTP exposure (docs/PLAN.md Phase 10, `dnd_ai.api.integration`):
register_external_system and map_external_identifier are reachable over
HTTP as of Phase 10 workstream 10 — both split into a connection-taking
`_..._impl` plus a public engine-based wrapper below, the same composition
every other command module in this package uses, so the API layer's
per-request transaction can run either directly. apply_foundry_combat_sync
has no such split (this module's own docstring above explains why its
three-transaction, advisory-lock design cannot compose with a caller-
supplied connection the way a single-transaction command can) and, until
Phase 11 workstreams 1-3, had no authoritative campaign_id to assert
against either — both addressed below.

R01 E3 (fresh final authorization). The claim (step 1) and the work (step 2) each run in a
`_planned_transaction`: a post-write `AuthorizationPlan` bound to the same lock connection, a FRESH set of
requirements from the caller's factory, and the final authorization check as the last statement before
COMMIT. A replay is a claim that returns early, so it is judged too. A refused work transaction rolls back every
combat and completion write and leaves the claim's `in_progress` job retryable (the fail step is not run for it);
a refused claim keeps no job for a new operation and discloses nothing for a replay. An existing operation must
belong to the route's campaign (via its encounter) before its payload or status is read: another campaign's route
gets the non-disclosing 404, never a replay, a 409 or a write to the job. Explicit Foundry device or connection
revocation is judged at the start of the request only (R01 plan 2.1, the owner's S4b decision).

Foundry combat-sync endpoint (Phase 11 workstream 3,
`apply_foundry_combat_sync_endpoint`): reachable as of this workstream at
`POST /campaigns/{campaign_id}/integration/foundry/combat-sync`, requiring
Foundry-adapter authentication (`dnd_ai.api.auth.
get_authenticated_user_id`'s `FoundrySystem` path, workstream 2) and
`canon.edit` in the target campaign — deliberately the identical
capability and "GM/adapter-level action for this first cut" reasoning
`dnd_ai.api.encounters._ENCOUNTER_MANAGE_CAPABILITY` already uses for
`resolve_combat_turn_endpoint`, not a new, narrower capability: this route
drives the exact same underlying mutation, and every default system role
that can resolve a combat turn through the portal (gm, assistant_gm)
should be able to do the identical thing through an authenticated Foundry
adapter without a bespoke role grant. Unlike every other route in
`dnd_ai.api.integration`, it calls
the public, engine-based `apply_foundry_combat_sync()` directly rather
than a connection-taking `_..._impl` — the one deliberate exception to
this package's "always use the impl form so the API layer's own
transaction owns the boundary" rule, because apply_foundry_combat_sync's
own three-transaction/advisory-lock shape *is* its transaction boundary;
composing it inside a second, outer request-scoped transaction would
either deadlock (nesting `lock_connection.begin()` calls) or silently
defeat the exactly-once claim/work/fail sequencing this module's own
docstring spends its opening section establishing. This route therefore
does not participate in `dnd_ai.api.deps.get_connection`'s per-request
transaction at all.

No `audit.change_log` row: this mirrors `dnd_ai.api.encounters.
resolve_combat_turn_endpoint` — the portal-facing route this Foundry
endpoint is the adapter-facing counterpart of — which never calls
`record_change_log` either. A combat turn's durable record is
`narrative.events`/`interaction.combat_actions` (created by the same
`_resolve_combat_turn_impl` both routes call) plus, for this route
specifically, `integration.sync_jobs`/`.delivery_attempts` — a more
specific trail than the generic `audit.change_log` table exists to
provide for actions with no other record of their own (contrast
`register_external_system_endpoint`, which has no other trail and so
does audit). This also means the "non-atomic audit" concern an earlier
draft of this docstring raised no longer applies: there is no
`audit.change_log` write to make atomic with apply_foundry_combat_sync's
own three transactions in the first place.

campaign_id resolution: the route's own `campaign_id` path parameter,
already authorized via `require_campaign_capability`, is passed straight
through as `apply_foundry_combat_sync`'s `campaign_id` argument — the
same "URL campaign_id, already authorized, flows into the locked-row
assertion" shape `resolve_combat_turn_endpoint` itself uses for
`_resolve_combat_turn_impl`. A mismatched or nonexistent encounter is
rejected by `_lock_encounter`'s existing `expected_campaign_id` check
exactly as it already is for the portal path — no new authorization logic
was needed here, only a caller now able to supply the argument that
already existed.

Foundry identity mapping (Phase 11 workstream 1, `link_foundry_identity`):
the first concrete step of "map Foundry users to authenticated platform
users" (docs/PLAN.md Phase 11). `security.external_identities`
(migration 080) already generalizes past pure OIDC — its schema is just
`(issuer, subject) -> user_id`, unique on `(issuer, subject) WHERE
revoked_at IS NULL`, with no column that requires `issuer` to be a real
OIDC issuer URL or `subject` to be an OIDC `sub` claim
(docs/architecture/DATABASE_MODEL.md §19.1). `link_foundry_identity`
reuses that same table rather than inventing a parallel Foundry-specific
mapping table: it derives a synthetic issuer, `foundry:<external_system_id>`
(`dnd_ai.domain.access.foundry_issuer` — shared with that module's own
`resolve_foundry_system_principal`, workstream 2's Foundry-adapter
authentication path, so both the write and the read side of this mapping
agree on the same format by construction), scoping the mapping to one
registered Foundry world so the same Foundry-side user id from two
different Foundry worlds can never collide. Because `integration.
external_systems` is already world-scoped
(this module's own docstring above) and `external_identities` carries no
`world_id` of its own, `expected_world_id` reuses exactly
`_external_system_world`'s existence/cross-world check
`map_external_identifier_endpoint` already relies on, closing the same
disclosure gap for this new route.

This intentionally maps identity only — establishing that "Foundry user X
in world W is platform user Y" — not authentication. A live Foundry
adapter still needs its own way to authenticate a request as "acting for
Foundry user X" (a bearer scheme distinct from the OIDC-bearer pipeline in
`dnd_ai.api.auth`, since a Foundry client is not an OIDC identity
provider); designing and wiring that, and then threading the campaign_id
it resolves through to `apply_foundry_combat_sync`
(`_resolve_combat_turn_impl`'s existing `campaign_id` parameter already
supports it — see that function's own docstring), is left to the next
Phase 11 workstream. Revoking a previously-linked Foundry identity is also
deliberately out of scope here — `link_foundry_identity` only ever
inserts or reassigns an active mapping; nothing in this workstream needs a
revoke path yet, and adding one speculatively would be exactly the kind of
un-asked-for abstraction this codebase avoids.
"""

import contextlib
import json
import logging
import secrets
import threading
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

from sqlalchemy import Connection, Engine, text

from dnd_ai.domain.access import (
    foundry_issuer,
    hash_foundry_system_key,
    resolve_user_by_external_identity,
)
from dnd_ai.domain.authorization import (
    AuthorizationPlan,
    AuthorizationPlanNotFinalizedError,
    PlanMode,
)
from dnd_ai.domain.errors import DomainAuthorizationError, SafeMessageError

from .ai_perspective import RequirementFactory, register_requirements
from .encounters import (
    EncounterNotFoundError,
    ResolveCombatTurnResult,
    _resolve_combat_turn_impl,
)

logger = logging.getLogger(__name__)

# Process-lifetime quarantine for advisory-lock connections that could be
# neither invalidated nor detached — see _quarantine_lock_connection()'s
# docstring. A private module-level list, not a class attribute or
# instance state, because the whole point is a strong reference that
# outlives any particular apply_foundry_combat_sync() call's stack frame;
# guarded by its own lock since apply_foundry_combat_sync() supports
# concurrent callers, any of which could reach this branch independently.
_QUARANTINED_LOCK_CONNECTIONS_LOCK = threading.Lock()
_QUARANTINED_LOCK_CONNECTIONS: list[Connection] = []


class ConflictingSyncPayloadError(SafeMessageError):
    """Raised when external_operation_id is reused with a payload that does
    not match the payload originally recorded for it — checked first,
    before status, so this can happen regardless of whether the original
    attempt completed, failed, or crashed mid-flight.

    Subclasses `SafeMessageError` (not a bare `ValueError`) so this maps
    to a fixed HTTP 409 — the same status `security.idempotent_requests`'
    own fingerprint mismatch already produces (`dnd_ai.api.idempotency`)
    for the identical "same key, different payload" situation — rather
    than the generic-`ValueError` handler's 400 (Phase 11 workstream 3,
    once this module's own `apply_foundry_combat_sync_endpoint` needed a
    real caller-facing status for this case). Setting this here, in
    `dnd_ai.domain.errors`-compatible fashion, avoids `dnd_ai.commands.
    integration` importing anything from `dnd_ai.api` — this codebase's
    commands never do (a one-way layering: `api` depends on `commands`,
    never the reverse)."""

    safe_status_code = 409
    safe_error_code = "conflict"
    safe_message = "This operation was already submitted with different details."


# Same CSPRNG entropy dnd_ai.commands.campaign_invitations'
# _INVITATION_TOKEN_ENTROPY_BYTES already uses for its own server-generated
# secret, and the same reasoning dnd_ai.domain.access.hash_foundry_system_key
# relies on for choosing plain SHA-256 over a slow KDF.
_FOUNDRY_SYSTEM_KEY_ENTROPY_BYTES = 32


class ExternalSystemNotFoundError(DomainAuthorizationError):
    """Raised by `_map_external_identifier_impl()` when `expected_world_id`
    is supplied and `external_system_id` either does not exist or belongs
    to a different world. `integration.enforce_external_identifier_world()`
    (revision 079) only guarantees `external_system_id` and `entity_id`
    agree with *each other* — it says nothing about whether either belongs
    to the *caller's own* authorized world, so an API caller authorized
    only for one campaign/world could otherwise target an
    `external_system_id` belonging to an entirely different world it has no
    access to. Mirrors `dnd_ai.commands.encounters.EncounterNotFoundError`'s
    reasoning: confirming a resource exists but belongs to a different
    world would itself be a disclosure to a caller only authorized for the
    world it expected, so both cases raise this identical, fixed 404."""


class UnlinkedFoundryPrincipalError(SafeMessageError):
    """Raised by `issue_foundry_system_key()` when `principal_foundry_user_id`
    has no active `link_foundry_identity` mapping for `external_system_id`
    yet. A plain, disclosing 400 (not `DomainAuthorizationError`'s fixed
    404) is deliberate and safe here: the caller already holds
    `access.manage` in a campaign whose world owns this exact
    `external_system_id` (checked by the same `expected_world_id` assertion
    every sibling command in this module already applies), so confirming
    "that Foundry user isn't linked to this system yet" discloses nothing
    the caller isn't already authorized to know — unlike
    `ExternalSystemNotFoundError`, which exists precisely because *that*
    check can be reached by a caller who is *not* yet authorized for the
    system named."""

    safe_status_code = 400
    safe_error_code = "unlinked_foundry_principal"
    safe_message = (
        "That Foundry user is not linked to a platform user for this external "
        "system yet — call link_foundry_identity first."
    )


@dataclass(frozen=True)
class RegisterExternalSystemResult:
    external_system_id: uuid.UUID


@dataclass(frozen=True)
class MapExternalIdentifierResult:
    external_identifier_id: uuid.UUID
    world_id: uuid.UUID


@dataclass(frozen=True)
class ApplyFoundryCombatSyncResult:
    sync_job_id: uuid.UUID
    combat_result: ResolveCombatTurnResult
    replayed: bool


def _register_external_system_impl(
    connection: Connection,
    *,
    world_id: uuid.UUID,
    system_type: str,
    display_name: str,
    external_reference: str | None = None,
) -> RegisterExternalSystemResult:
    """The actual work of register_external_system(), on a connection the
    caller already has open — see dnd_ai.commands.encounters.
    _resolve_combat_turn_impl's docstring for the composable-
    implementation/public-wrapper pattern this mirrors. A caller that owns
    the surrounding transaction itself (e.g. the API layer's per-request
    connection) calls this directly."""
    external_system_id = connection.execute(
        text("""
            INSERT INTO integration.external_systems
                (world_id, system_type, display_name, external_reference)
            VALUES (:world, :type, :name, :reference)
            RETURNING external_system_id
        """),
        {
            "world": world_id,
            "type": system_type,
            "name": display_name,
            "reference": external_reference,
        },
    ).scalar()
    assert isinstance(external_system_id, uuid.UUID)
    return RegisterExternalSystemResult(external_system_id=external_system_id)


def register_external_system(
    engine: Engine,
    *,
    world_id: uuid.UUID,
    system_type: str,
    display_name: str,
    external_reference: str | None = None,
) -> RegisterExternalSystemResult:
    """Register an external system (e.g. a Foundry world, a Discord guild)
    for a world. Public convenience API: opens and commits its own
    transaction. See _register_external_system_impl() for the composable
    form a caller with its own transaction (e.g. an API command endpoint)
    uses instead."""
    with engine.begin() as connection:
        return _register_external_system_impl(
            connection,
            world_id=world_id,
            system_type=system_type,
            display_name=display_name,
            external_reference=external_reference,
        )


def _external_system_world(connection: Connection, external_system_id: uuid.UUID) -> uuid.UUID:
    value = connection.execute(
        text("SELECT world_id FROM integration.external_systems WHERE external_system_id = :s"),
        {"s": external_system_id},
    ).scalar()
    if value is None:
        raise ExternalSystemNotFoundError(f"external system {external_system_id} does not exist")
    assert isinstance(value, uuid.UUID)
    return value


def _map_external_identifier_impl(
    connection: Connection,
    *,
    external_system_id: uuid.UUID,
    entity_id: uuid.UUID,
    external_kind: str,
    external_id: str,
    expected_world_id: uuid.UUID | None = None,
) -> MapExternalIdentifierResult:
    """The actual work of map_external_identifier(), on a connection the
    caller already has open — see dnd_ai.commands.encounters.
    _resolve_combat_turn_impl's docstring for the composable-
    implementation/public-wrapper pattern this mirrors. A caller that owns
    the surrounding transaction itself (e.g. the API layer's per-request
    connection) calls this directly.

    Create or refresh the mapping between an internal entity and its
    representation in an external system. Upserts on
    ux_external_identifiers_system_kind_external so re-registering the same
    external object is idempotent.

    expected_world_id, when supplied, asserts external_system_id belongs to
    that world before writing anything (_external_system_world, raising
    ExternalSystemNotFoundError otherwise) — external_system_id's own
    world_id is immutable once created (no command in this codebase ever
    reparents an integration.external_systems row to a different world), so
    a plain SELECT suffices here; unlike dnd_ai.commands.encounters.
    _lock_encounter, there is no concurrent-mutation race this check needs
    a row lock to close. expected_world_id=None (every direct/
    administrative caller today) skips only this assertion, the same
    "unscoped mode" dnd_ai.commands.encounters._lock_encounter's own
    expected_campaign_id=None already establishes."""
    world_id: uuid.UUID | None = None
    if expected_world_id is not None:
        world_id = _external_system_world(connection, external_system_id)
        if world_id != expected_world_id:
            raise ExternalSystemNotFoundError(
                f"external system {external_system_id} belongs to world {world_id!r}, "
                f"not {expected_world_id!r}"
            )

    value = connection.execute(
        text("""
            INSERT INTO integration.external_identifiers
                (external_system_id, entity_id, external_kind, external_id, last_synced_at)
            VALUES (:system, :entity, :kind, :external, now())
            ON CONFLICT (external_system_id, external_kind, external_id)
            DO UPDATE SET entity_id = EXCLUDED.entity_id, last_synced_at = now(),
                          updated_at = now()
            RETURNING external_identifier_id
        """),
        {
            "system": external_system_id,
            "entity": entity_id,
            "kind": external_kind,
            "external": external_id,
        },
    ).scalar()
    assert isinstance(value, uuid.UUID)

    if world_id is None:
        world_id = _external_system_world(connection, external_system_id)

    return MapExternalIdentifierResult(external_identifier_id=value, world_id=world_id)


def map_external_identifier(
    engine: Engine,
    *,
    external_system_id: uuid.UUID,
    entity_id: uuid.UUID,
    external_kind: str,
    external_id: str,
    expected_world_id: uuid.UUID | None = None,
) -> MapExternalIdentifierResult:
    """Create or refresh the mapping between an internal entity and its
    representation in an external system. Public convenience API: opens and
    commits its own transaction. See _map_external_identifier_impl() for
    the composable form a caller with its own transaction (e.g. an API
    command endpoint) uses instead."""
    with engine.begin() as connection:
        return _map_external_identifier_impl(
            connection,
            external_system_id=external_system_id,
            entity_id=entity_id,
            external_kind=external_kind,
            external_id=external_id,
            expected_world_id=expected_world_id,
        )


@dataclass(frozen=True)
class LinkFoundryIdentityResult:
    external_identity_id: uuid.UUID
    world_id: uuid.UUID


def _link_foundry_identity_impl(
    connection: Connection,
    *,
    external_system_id: uuid.UUID,
    foundry_user_id: str,
    user_id: uuid.UUID,
    expected_world_id: uuid.UUID | None = None,
) -> LinkFoundryIdentityResult:
    """The actual work of link_foundry_identity(), on a connection the
    caller already has open — see _map_external_identifier_impl's own
    docstring for the composable-implementation/public-wrapper pattern
    this mirrors.

    Maps foundry_user_id (the Foundry-side user id) under external_system_id
    to an existing platform user_id, by upserting a
    security.external_identities row keyed on (issuer, subject) =
    (foundry_issuer(external_system_id), foundry_user_id). A repeat call
    for the same (external_system_id, foundry_user_id) reassigns the
    mapping to whatever user_id is supplied — the same "re-registering the
    same external object is idempotent" upsert semantics
    _map_external_identifier_impl already documents for its own table — so
    a GM correcting a mis-linked Foundry user simply calls this again
    rather than needing a separate revoke-then-relink flow. A nonexistent
    user_id is rejected as a 400 by security.external_identities' own
    user_id foreign key (the same reliance dnd_ai.commands.memberships.
    create_campaign_membership's own docstring documents for
    security.campaign_memberships.user_id).

    expected_world_id, when supplied, asserts external_system_id belongs to
    that world before writing anything — identical in shape and purpose to
    _map_external_identifier_impl's own expected_world_id argument;
    expected_world_id=None skips only this assertion."""
    world_id = _external_system_world(connection, external_system_id)
    if expected_world_id is not None and world_id != expected_world_id:
        raise ExternalSystemNotFoundError(
            f"external system {external_system_id} belongs to world {world_id!r}, "
            f"not {expected_world_id!r}"
        )

    issuer = foundry_issuer(external_system_id)
    value = connection.execute(
        text("""
            INSERT INTO security.external_identities (user_id, issuer, subject, linked_at)
            VALUES (:user, :issuer, :subject, now())
            ON CONFLICT (issuer, subject) WHERE revoked_at IS NULL
            DO UPDATE SET user_id = EXCLUDED.user_id, linked_at = now()
            RETURNING external_identity_id
        """),
        {"user": user_id, "issuer": issuer, "subject": foundry_user_id},
    ).scalar()
    assert isinstance(value, uuid.UUID)

    return LinkFoundryIdentityResult(external_identity_id=value, world_id=world_id)


def link_foundry_identity(
    engine: Engine,
    *,
    external_system_id: uuid.UUID,
    foundry_user_id: str,
    user_id: uuid.UUID,
    expected_world_id: uuid.UUID | None = None,
) -> LinkFoundryIdentityResult:
    """Map a Foundry-side user id to an existing platform user. Public
    convenience API: opens and commits its own transaction. See
    _link_foundry_identity_impl() for the composable form a caller with
    its own transaction (e.g. an API command endpoint) uses instead."""
    with engine.begin() as connection:
        return _link_foundry_identity_impl(
            connection,
            external_system_id=external_system_id,
            foundry_user_id=foundry_user_id,
            user_id=user_id,
            expected_world_id=expected_world_id,
        )


@dataclass(frozen=True)
class IssueFoundrySystemKeyResult:
    external_system_id: uuid.UUID
    world_id: uuid.UUID
    raw_key: str
    principal_user_id: uuid.UUID


def _issue_foundry_system_key_impl(
    connection: Connection,
    *,
    external_system_id: uuid.UUID,
    principal_foundry_user_id: str,
    expected_world_id: uuid.UUID | None = None,
) -> IssueFoundrySystemKeyResult:
    """The actual work of issue_foundry_system_key(), on a connection the
    caller already has open — see _link_foundry_identity_impl's own
    docstring for the composable-implementation/public-wrapper pattern
    this mirrors.

    Mints a fresh, high-entropy system-level credential for
    external_system_id (`secrets.token_urlsafe(_FOUNDRY_SYSTEM_KEY_
    ENTROPY_BYTES)`, the same CSPRNG `create_campaign_invitation` already
    uses for its own token), stores only its hash
    (`dnd_ai.domain.access.hash_foundry_system_key`) in `integration.
    external_systems.system_key_hash` (migration 089), and — the second
    Phase 11 workstream 2 correction, migration 092 — *binds* it in the
    same statement to exactly one platform principal: the user
    `principal_foundry_user_id` already resolves to via a prior
    `link_foundry_identity` call for this same external_system_id. This
    closes a Critical authentication defect the credential's first design
    had — see `dnd_ai.domain.access.resolve_foundry_system_principal`'s own
    docstring for the full account — by removing the step that let a
    *caller*, not the credential's own issuance, decide which platform user
    a presented key would authenticate as. `principal_foundry_user_id` must
    already be linked (`UnlinkedFoundryPrincipalError` otherwise): this
    function only *binds* an existing mapping to a credential, it does not
    create one — `link_foundry_identity` remains the only way to establish
    "Foundry user X is platform user Y" in the first place, so the ordering
    a GM must follow (register, then link the intended principal, then
    issue a key naming that same Foundry user id) is enforced structurally,
    not merely documented.

    The raw key is returned to the caller exactly once, in this result,
    and is never logged, persisted, or otherwise retrievable again. Calling
    this again for the same external_system_id — with the same or a
    different principal_foundry_user_id — overwrites both the prior hash
    and the prior binding (`ux_external_systems_system_key_hash` allows
    this: a plain UPDATE, not an INSERT — no unique-violation possible),
    immediately and silently invalidating whatever credential a Foundry
    adapter was previously using — rotation, not addition; re-binding to a
    different principal in the same call is deliberate, not an oversight,
    since a GM rotating a compromised key and simultaneously handing it to
    a different principal is a single, atomic operation, not two. There is
    deliberately no separate "revoke without replacing" operation in this
    workstream: a GM who wants a system unable to authenticate at all can
    already deactivate it wholesale via its existing `is_active` column
    (checked by `resolve_foundry_system_principal`), and adding a second,
    narrower revoke path with no caller yet would be exactly the
    speculative surface this codebase avoids.

    expected_world_id, when supplied, asserts external_system_id belongs
    to that world before writing anything — identical in shape and
    purpose to _link_foundry_identity_impl's own expected_world_id
    argument; expected_world_id=None skips only this assertion."""
    world_id = _external_system_world(connection, external_system_id)
    if expected_world_id is not None and world_id != expected_world_id:
        raise ExternalSystemNotFoundError(
            f"external system {external_system_id} belongs to world {world_id!r}, "
            f"not {expected_world_id!r}"
        )

    principal_user_id = resolve_user_by_external_identity(
        connection,
        issuer=foundry_issuer(external_system_id),
        subject=principal_foundry_user_id,
    )
    if principal_user_id is None:
        raise UnlinkedFoundryPrincipalError(
            f"Foundry user {principal_foundry_user_id!r} has no active link_foundry_identity "
            f"mapping for external system {external_system_id}"
        )

    raw_key = secrets.token_urlsafe(_FOUNDRY_SYSTEM_KEY_ENTROPY_BYTES)
    key_hash = hash_foundry_system_key(raw_key)
    connection.execute(
        text("""
            UPDATE integration.external_systems
            SET system_key_hash = :hash, system_key_principal_user_id = :principal,
                updated_at = now()
            WHERE external_system_id = :system
        """),
        {"hash": key_hash, "principal": principal_user_id, "system": external_system_id},
    )

    return IssueFoundrySystemKeyResult(
        external_system_id=external_system_id,
        world_id=world_id,
        raw_key=raw_key,
        principal_user_id=principal_user_id,
    )


def issue_foundry_system_key(
    engine: Engine,
    *,
    external_system_id: uuid.UUID,
    principal_foundry_user_id: str,
    expected_world_id: uuid.UUID | None = None,
) -> IssueFoundrySystemKeyResult:
    """Mint (or rotate) external_system_id's Foundry-adapter system
    credential, bound to the platform user principal_foundry_user_id is
    already linked to. Public convenience API: opens and commits its own
    transaction. See _issue_foundry_system_key_impl() for the composable
    form a caller with its own transaction (e.g. an API command endpoint)
    uses instead."""
    with engine.begin() as connection:
        return _issue_foundry_system_key_impl(
            connection,
            external_system_id=external_system_id,
            principal_foundry_user_id=principal_foundry_user_id,
            expected_world_id=expected_world_id,
        )


def _canonical_payload(
    *,
    encounter_id: uuid.UUID,
    round_number: int,
    turn_order: int,
    actor_entity_id: uuid.UUID,
    world_time_id: uuid.UUID,
    action_kind: str,
    target_entity_id: uuid.UUID | None,
    item_instance_id: uuid.UUID | None,
    spell_id: uuid.UUID | None,
    hit: bool | None,
    damage_amount: int | None,
    damage_type_id: uuid.UUID | None,
    resulting_condition_id: uuid.UUID | None,
    interaction_type_code: str,
    session_id: uuid.UUID | None,
    event_details: str | None,
    raw_payload: dict[str, Any] | None,
) -> dict[str, Any]:
    """The full set of arguments that determine a combat-sync operation's
    meaning — persisted as sync_jobs.payload_jsonb and used to detect a
    conflicting replay under the same external_operation_id. Mirrors every
    argument `dnd_ai.commands.encounters._resolve_combat_turn_impl` itself
    accepts (except campaign_id, which is an authorization assertion, not
    part of what the operation *means* — two callers submitting the
    identical combat action from different authorized campaigns would
    still be the same operation) — added in Phase 11 workstream 3 so
    `apply_foundry_combat_sync`'s HTTP endpoint has full parity with
    `dnd_ai.api.encounters.resolve_combat_turn_endpoint` rather than
    silently dropping item/spell/damage-type/condition/session/detail
    information a Foundry adapter submits."""
    return {
        "encounter_id": str(encounter_id),
        "round_number": round_number,
        "turn_order": turn_order,
        "actor_entity_id": str(actor_entity_id),
        "world_time_id": str(world_time_id),
        "action_kind": action_kind,
        "target_entity_id": str(target_entity_id) if target_entity_id is not None else None,
        "item_instance_id": str(item_instance_id) if item_instance_id is not None else None,
        "spell_id": str(spell_id) if spell_id is not None else None,
        "hit": hit,
        "damage_amount": damage_amount,
        "damage_type_id": str(damage_type_id) if damage_type_id is not None else None,
        "resulting_condition_id": (
            str(resulting_condition_id) if resulting_condition_id is not None else None
        ),
        "interaction_type_code": interaction_type_code,
        "session_id": str(session_id) if session_id is not None else None,
        "event_details": event_details,
        "raw_payload": raw_payload,
    }


def _find_existing_sync_job(
    connection: Connection, *, external_system_id: uuid.UUID, external_operation_id: str
) -> Any:
    return connection.execute(
        text("""
            SELECT sync_job_id, status, payload_jsonb, resulting_event_id,
                   resulting_encounter_turn_id, target_encounter_id
            FROM integration.sync_jobs
            WHERE external_system_id = :system AND external_operation_id = :operation
            FOR UPDATE
        """),
        {"system": external_system_id, "operation": external_operation_id},
    ).one_or_none()


class _PlannedState:
    """What a caller needs to know after a `_planned_transaction` raised: whether the failure was the final
    authorization check (or the commit guard's refusal of it), as opposed to a failure of the work itself."""

    def __init__(self) -> None:
        self.final_refused = False


@contextlib.contextmanager
def _planned_transaction(
    connection: Connection,
    *,
    actor_user_id: uuid.UUID,
    campaign_id: uuid.UUID,
    requirements: RequirementFactory,
    state: _PlannedState,
) -> Iterator[None]:
    """One transaction on `connection` (the connection that holds the operation's advisory lock) judged by its own
    post-write `AuthorizationPlan` (R01 E3). It opens the transaction, binds a plan, registers a FRESH set of
    requirements (the factory is called once per transaction, so no verdict crosses one), runs the body, makes the
    final authorization check the last statement, and commits. Any failure rolls the transaction back. The
    connection is never closed here: it stays the one connection of the call, so the advisory lock and the
    single-connection pool guarantee are untouched. `state.final_refused` is set when the final check (or the commit
    guard) is what failed."""
    try:
        with connection.begin():
            plan = AuthorizationPlan.begin(
                connection,
                actor_user_id=actor_user_id,
                campaign_id=campaign_id,
                mode=PlanMode.POST_WRITE,
            )
            register_requirements(connection, plan, requirements)
            yield
            try:
                if not plan.finalised:
                    plan.finalize(connection)
            except BaseException:
                state.final_refused = True
                raise
    except AuthorizationPlanNotFinalizedError:
        state.final_refused = True
        raise


def _require_job_in_campaign(
    connection: Connection, *, target_encounter_id: uuid.UUID | None, campaign_id: uuid.UUID
) -> None:
    """An existing operation (replay, conflict check or retry) belongs to the campaign of its encounter. Another
    campaign's route sees the same non-disclosing 404 an unknown encounter gives: no result, no 409 that confirms the
    operation id, and no write to the job (R01 E3, finding F-1). A plain read: no row lock."""
    owner = (
        connection.execute(
            text("SELECT campaign_id FROM narrative.encounters WHERE encounter_id = :e"),
            {"e": target_encounter_id},
        ).scalar()
        if target_encounter_id is not None
        else None
    )
    if owner != campaign_id:
        raise EncounterNotFoundError("the operation's encounter is not in this campaign")


def _reconstruct_combat_result(
    connection: Connection,
    *,
    resulting_event_id: uuid.UUID | None,
    resulting_encounter_turn_id: uuid.UUID,
) -> ResolveCombatTurnResult:
    combat_action_id = connection.execute(
        text(
            "SELECT combat_action_id FROM narrative.encounter_turns WHERE encounter_turn_id = :turn"
        ),
        {"turn": resulting_encounter_turn_id},
    ).scalar()
    assert isinstance(combat_action_id, uuid.UUID)

    previous_hit_points: int | None = None
    new_hit_points: int | None = None
    if resulting_event_id is not None:
        row = connection.execute(
            text("""
                SELECT previous_value, new_value FROM narrative.event_effects
                WHERE event_id = :event AND target_component = 'current_hit_points'
            """),
            {"event": resulting_event_id},
        ).one_or_none()
        if row is not None:
            previous_hit_points, new_hit_points = row.previous_value, row.new_value

    return ResolveCombatTurnResult(
        encounter_turn_id=resulting_encounter_turn_id,
        combat_action_id=combat_action_id,
        event_id=resulting_event_id,
        previous_hit_points=previous_hit_points,
        new_hit_points=new_hit_points,
    )


def _insert_sync_job(
    connection: Connection,
    *,
    external_system_id: uuid.UUID,
    direction: str,
    job_type: str,
    target_encounter_id: uuid.UUID | None = None,
    target_entity_id: uuid.UUID | None = None,
    external_operation_id: str | None = None,
    payload: dict[str, Any] | None = None,
) -> uuid.UUID:
    sync_job_id = connection.execute(
        text("""
            INSERT INTO integration.sync_jobs
                (external_system_id, direction, job_type, target_entity_id,
                 target_encounter_id, status, payload_jsonb, external_operation_id)
            VALUES (:system, :direction, :job_type, :entity, :encounter, 'in_progress', :payload,
                    :operation)
            RETURNING sync_job_id
        """),
        {
            "system": external_system_id,
            "direction": direction,
            "job_type": job_type,
            "entity": target_entity_id,
            "encounter": target_encounter_id,
            "payload": json.dumps(payload) if payload is not None else None,
            "operation": external_operation_id,
        },
    ).scalar()
    assert isinstance(sync_job_id, uuid.UUID)
    return sync_job_id


def _next_attempt_number(connection: Connection, sync_job_id: uuid.UUID) -> int:
    value = connection.execute(
        text(
            "SELECT COALESCE(MAX(attempt_number), 0) + 1 FROM integration.delivery_attempts "
            "WHERE sync_job_id = :job"
        ),
        {"job": sync_job_id},
    ).scalar()
    assert isinstance(value, int)
    return value


def _unlock_advisory_lock(connection: Connection, lock_params: dict[str, str]) -> bool:
    """Release the session-scoped advisory lock held by connection, and
    report whether PostgreSQL confirms this session actually held (and
    released) it — pg_advisory_unlock() returns false rather than raising
    when the session doesn't hold the lock, so the caller must check the
    return value, not just catch exceptions. Raises if the unlock
    statement or its commit itself fails (e.g. the connection is already
    broken). Factored out of apply_foundry_combat_sync()'s cleanup so the
    unlock-failure path is directly testable via monkeypatch."""
    released = connection.execute(
        text("SELECT pg_advisory_unlock(hashtext(:a), hashtext(:b))"), lock_params
    ).scalar()
    connection.commit()
    return released is True


def _quarantine_lock_connection(connection: Connection, lock_params: dict[str, str]) -> None:
    """Retain a strong, process-lifetime reference to connection, called
    only from _release_lock_connection()'s double-failure branch (both
    invalidate() and detach() raised, so the lock's status and the
    connection's own state are both unknown).

    Merely *not* calling close() on connection is not sufficient by
    itself: once apply_foundry_combat_sync() returns, its local
    `lock_connection` reference goes out of scope, and if nothing else
    references the object it becomes eligible for garbage collection.
    SQLAlchemy's pooled-connection wrapper can implement a finalizer
    (`__del__`) that, for a connection never explicitly closed, attempts
    to return it to the pool itself — which is exactly the outcome this
    entire cleanup state machine exists to prevent, reached anyway
    through Python's own memory management rather than an explicit
    close() call. Appending connection to this module-level list gives it
    a strong reference that outlives the caller's stack frame for the
    rest of the process's life, so the garbage collector can never
    finalize it and no implicit return-to-pool can ever happen.

    This deliberately, permanently consumes one checkout from the
    connection pool per call — the pool's effective size shrinks by one,
    for good, every time this function runs. There is no automatic
    retry, close, or recycling of a quarantined connection: doing so
    would reintroduce the exact risk (returning a possibly still
    lock-owning session to the pool) this function exists to eliminate.
    Reclaiming the leaked capacity requires a process restart, or
    deliberate, informed operator intervention — never an automatic path
    inside this module.

    Logs at CRITICAL so the resource loss is operationally visible rather
    than a silent, slow pool-capacity leak — includes only the
    already-non-secret lock identifiers (external_system_id,
    external_operation_id) and the running quarantine size, never
    credentials or the operation's payload.
    """
    with _QUARANTINED_LOCK_CONNECTIONS_LOCK:
        _QUARANTINED_LOCK_CONNECTIONS.append(connection)
        quarantined_count = len(_QUARANTINED_LOCK_CONNECTIONS)
    logger.critical(
        "Advisory-lock connection quarantined: invalidate() and detach() both failed after "
        "an unconfirmed unlock (external_system_id=%s, external_operation_id=%s). This "
        "connection can never be closed, invalidated, or reused safely, and is being held "
        "in memory for the rest of this process's life to guarantee it is never returned to "
        "the connection pool. This permanently consumes one pool checkout; %d connection(s) "
        "are now quarantined this way. Restart the process to reclaim the leaked capacity.",
        lock_params.get("a"),
        lock_params.get("b"),
        quarantined_count,
    )


def _release_lock_connection(connection: Connection, lock_params: dict[str, str]) -> None:
    """Release the advisory lock held by connection and finalize the
    connection wrapper — the entire body of apply_foundry_combat_sync()'s
    finally block, factored out so its state machine is directly testable
    via monkeypatch/fault injection rather than only observable through
    the full end-to-end call. Every step is independently guarded: no
    exception raised in here may ever propagate out, so nothing here can
    replace an exception already propagating from the caller's try block
    (a domain failure, a claim/work/fail-step exception, or a normal
    return).

    State machine:
      1. Attempt the unlock and confirm it via pg_advisory_unlock()'s own
         boolean result (_unlock_advisory_lock) — a raised exception here
         is treated the same as an unconfirmed (false) result.
      2. Confirmed released: the physical session no longer holds the
         lock, so an ordinary close() (return the connection to the pool
         for reuse) is safe. A close() failure here is suppressed — it
         cannot mask the operation's real result, and the DBAPI
         connection either closes cleanly or the pool discovers the
         problem on a future checkout (pool_pre_ping's job, not this
         function's).
      3. Not confirmed: the physical session might still hold the lock,
         so it must never be recycled back into the pool under any
         circumstance.
         a. Try invalidate() — this immediately discards/closes the
            underlying DBAPI connection and marks the pool to never
            reuse it. If it succeeds, a plain close() afterward only
            finalizes the (already harmless) wrapper, guarded the same
            way as the confirmed-unlock path.
         b. If invalidate() itself raises, it can no longer be trusted
            to have discarded the DBAPI connection — calling an ordinary
            attached close() at that point would return an untouched,
            possibly lock-owning physical session straight back into the
            pool for some future, unrelated caller to silently inherit.
            detach() is the documented public SQLAlchemy mechanism for
            exactly this situation: it severs this Connection's
            underlying DBAPI connection from the pool's rotation
            entirely, so a close() that follows physically closes the
            DBAPI connection (terminating the PostgreSQL backend
            session, which releases every session-scoped advisory lock
            it held) instead of recycling it. Whether detach() itself
            succeeded is tracked explicitly — close() is only called
            when it did.
         c. If detach() *also* raises, there is no further documented
            public SQLAlchemy mechanism left to reach for, and this
            function does not fall back to any private Pool/Engine
            internals to force one. Calling an ordinary close() at this
            point would be exactly the mistake step 3b exists to avoid —
            it could return a session that may still hold the advisory
            lock straight back into the pool's rotation for reuse. So
            this branch calls neither close() nor detach() again — but
            simply *not* calling close() is not, by itself, a guarantee:
            once this function returns and apply_foundry_combat_sync()'s
            own `lock_connection` reference goes out of scope, an
            unreferenced connection becomes eligible for garbage
            collection, and SQLAlchemy's pooled-connection wrapper can
            implement a finalizer that returns a never-explicitly-closed
            connection to the pool anyway — reaching the exact outcome
            this whole state machine exists to prevent, just via Python's
            memory management instead of an explicit call. This branch
            therefore hands the connection to
            _quarantine_lock_connection() (see its own docstring), which
            retains a strong, process-lifetime reference to it so it can
            never be garbage-collected. That is a real, permanent
            resource leak (the pool's effective size shrinks by one
            connection for the rest of the process's life), and neither
            this docstring nor the quarantine function's own pretends
            otherwise — it also logs at CRITICAL so the loss is
            operationally visible. It is accepted as the lesser failure:
            a single leaked, permanently-inert connection is recoverable
            by restarting the process; a live physical session that may
            still own a session-scoped advisory lock, silently handed to
            some future unrelated caller, is a correctness bug that can
            hang that caller indefinitely with no visible cause. This
            branch is only reachable when both invalidate() and detach()
            — two independent, normally very reliable SQLAlchemy/DBAPI
            operations — have both failed, which in practice means the
            underlying connection or process is already in serious
            trouble.
    """
    try:
        unlock_confirmed = _unlock_advisory_lock(connection, lock_params)
    except Exception:
        unlock_confirmed = False

    if unlock_confirmed:
        with contextlib.suppress(Exception):
            connection.close()
        return

    try:
        connection.invalidate()
    except Exception:
        detached = False
        try:
            connection.detach()
            detached = True
        except Exception:
            detached = False

        if detached:
            with contextlib.suppress(Exception):
                connection.close()
        else:
            # Both invalidate() and detach() failed. Do not call an
            # ordinary close() here — see step 3c above. Quarantine is
            # the only remaining guarantee that this connection can never
            # be returned to the pool, whether by an explicit call or by
            # garbage collection.
            with contextlib.suppress(Exception):
                _quarantine_lock_connection(connection, lock_params)
    else:
        with contextlib.suppress(Exception):
            connection.close()


def _fail_sync_job(connection: Connection, *, sync_job_id: uuid.UUID, error_message: str) -> None:
    """Mark a sync job failed and log the attempt, in the caller's own
    (separate, post-rollback) transaction. Never called for a replay —
    only once the "work" transaction (domain mutation + completion) has
    already rolled back in full."""
    connection.execute(
        text("""
            UPDATE integration.sync_jobs
            SET status = 'failed', error_message = :error, updated_at = now()
            WHERE sync_job_id = :job
        """),
        {"error": error_message, "job": sync_job_id},
    )
    attempt_number = _next_attempt_number(connection, sync_job_id)
    connection.execute(
        text("""
            INSERT INTO integration.delivery_attempts (sync_job_id, attempt_number, succeeded,
                                                         response_summary)
            VALUES (:job, :number, false, :summary)
        """),
        {"job": sync_job_id, "number": attempt_number, "summary": error_message},
    )


def _complete_sync_job(
    connection: Connection,
    *,
    sync_job_id: uuid.UUID,
    external_system_id: uuid.UUID,
    target_encounter_id: uuid.UUID | None,
    target_entity_id: uuid.UUID | None,
    resulting_event_id: uuid.UUID | None,
    resulting_encounter_turn_id: uuid.UUID,
) -> None:
    """Mark a sync job completed, log the successful delivery attempt, and
    upsert its current integration.sync_state row — called from inside the
    same transaction as the domain mutation that produced its arguments
    (see apply_foundry_combat_sync()'s "work" step), so any failure here
    rolls back that mutation too rather than leaving it committed against
    a job that never finished.

    The sync_state upsert is a single atomic `INSERT ... ON CONFLICT ...
    DO UPDATE` against whichever of sync_state's two partial unique
    indexes matches the target actually set
    (ck_sync_state_exactly_one_target guarantees exactly one is) — not a
    SELECT-then-INSERT. Two different operation ids racing to complete for
    the *same* target (a case the advisory lock does not serialize, since
    it is keyed per operation id, not per target) are safe: Postgres
    itself serializes the two upserts at the row level, so the second
    writer blocks on the first's row lock until it commits and then
    applies its own update — last_sync_job_id deterministically ends up as
    whichever of the two genuinely committed last, and exactly one
    sync_state row exists either way.
    """
    connection.execute(
        text("""
            UPDATE integration.sync_jobs
            SET status = 'completed', resulting_event_id = :event,
                resulting_encounter_turn_id = :turn, error_message = NULL, updated_at = now()
            WHERE sync_job_id = :job
        """),
        {"event": resulting_event_id, "turn": resulting_encounter_turn_id, "job": sync_job_id},
    )
    attempt_number = _next_attempt_number(connection, sync_job_id)
    connection.execute(
        text("""
            INSERT INTO integration.delivery_attempts (sync_job_id, attempt_number, succeeded)
            VALUES (:job, :number, true)
        """),
        {"job": sync_job_id, "number": attempt_number},
    )

    if target_entity_id is not None:
        connection.execute(
            text("""
                INSERT INTO integration.sync_state
                    (external_system_id, target_entity_id, target_encounter_id, last_sync_job_id,
                     last_synced_at, sync_status)
                VALUES (:system, :entity, NULL, :job, now(), 'synced')
                ON CONFLICT (external_system_id, target_entity_id) WHERE target_entity_id IS NOT NULL
                DO UPDATE SET last_sync_job_id = EXCLUDED.last_sync_job_id,
                              last_synced_at = EXCLUDED.last_synced_at,
                              sync_status = 'synced', updated_at = now()
            """),
            {"system": external_system_id, "entity": target_entity_id, "job": sync_job_id},
        )
    else:
        assert target_encounter_id is not None, (
            "ck_sync_state_exactly_one_target requires exactly one of "
            "target_entity_id/target_encounter_id"
        )
        connection.execute(
            text("""
                INSERT INTO integration.sync_state
                    (external_system_id, target_entity_id, target_encounter_id, last_sync_job_id,
                     last_synced_at, sync_status)
                VALUES (:system, NULL, :encounter, :job, now(), 'synced')
                ON CONFLICT (external_system_id, target_encounter_id)
                    WHERE target_encounter_id IS NOT NULL
                DO UPDATE SET last_sync_job_id = EXCLUDED.last_sync_job_id,
                              last_synced_at = EXCLUDED.last_synced_at,
                              sync_status = 'synced', updated_at = now()
            """),
            {"system": external_system_id, "encounter": target_encounter_id, "job": sync_job_id},
        )


def apply_foundry_combat_sync(
    engine: Engine,
    *,
    actor_user_id: uuid.UUID,
    campaign_id: uuid.UUID,
    requirements: RequirementFactory,
    external_system_id: uuid.UUID,
    external_operation_id: str,
    encounter_id: uuid.UUID,
    round_number: int,
    turn_order: int,
    actor_entity_id: uuid.UUID,
    world_time_id: uuid.UUID,
    action_kind: str = "attack",
    target_entity_id: uuid.UUID | None = None,
    item_instance_id: uuid.UUID | None = None,
    spell_id: uuid.UUID | None = None,
    hit: bool | None = None,
    damage_amount: int | None = None,
    damage_type_id: uuid.UUID | None = None,
    resulting_condition_id: uuid.UUID | None = None,
    interaction_type_code: str = "attack",
    session_id: uuid.UUID | None = None,
    event_details: str | None = None,
    raw_payload: dict[str, Any] | None = None,
) -> ApplyFoundryCombatSyncResult:
    """Route an inbound Foundry combat-turn payload through the real combat-
    resolution logic (never a raw write), exactly once per
    external_operation_id, with the domain mutation and its successful
    completion bookkeeping committing or rolling back together — see this
    module's docstring for the full three-step transaction design, the
    single-connection/advisory-lock concurrency model, and the
    replay/retry/conflict rules.

    R01 E3 (fresh final authorization): `actor_user_id` and `campaign_id` are required, and `requirements` is a
    FACTORY of the route's authority requirements (at least one). The claim and work transactions each bind their own
    post-write plan on the same lock connection, call the factory afresh, and make the final authorization check
    their last statement before COMMIT: a lapse of authority refuses and rolls that transaction back (a refused work
    transaction keeps no combat state, no completion and no attempt; a refused claim keeps no job and discloses no
    replay). The operation's own campaign binding is checked first for an existing job: another campaign's route gets
    the non-disclosing 404 (`EncounterNotFoundError`), never a replay, a 409 or a write to the job. There is no
    unscoped mode any more: `campaign_id` is the authorized campaign and is passed straight through to
    `_resolve_combat_turn_impl`, which requires it to match the *locked* encounter's own campaign atomically with the
    encounter's `FOR UPDATE` lock (`dnd_ai.commands.encounters._lock_encounter`).

    The fail step is skipped when the work transaction's final check (or the commit guard) is what refused: nothing
    durable is written for a request whose authority lapsed, and the claim's `in_progress` job stays retryable.

    item_instance_id/spell_id/damage_type_id/resulting_condition_id/
    interaction_type_code/session_id/event_details (Phase 11 workstream 3)
    are passed straight through to _resolve_combat_turn_impl, which has
    always accepted them — this function simply didn't expose them before,
    silently dropping anything a caller supplied. Added for parity with
    dnd_ai.api.encounters.resolve_combat_turn_endpoint now that this
    function gets its own HTTP endpoint expected to support the same
    inputs. All are included in _canonical_payload, so a replayed
    external_operation_id whose item/spell/condition/etc. disagrees with
    the original call is still detected as a conflicting payload, not
    silently ignored.
    """
    payload = _canonical_payload(
        encounter_id=encounter_id,
        round_number=round_number,
        turn_order=turn_order,
        actor_entity_id=actor_entity_id,
        world_time_id=world_time_id,
        action_kind=action_kind,
        target_entity_id=target_entity_id,
        item_instance_id=item_instance_id,
        spell_id=spell_id,
        hit=hit,
        damage_amount=damage_amount,
        damage_type_id=damage_type_id,
        resulting_condition_id=resulting_condition_id,
        interaction_type_code=interaction_type_code,
        session_id=session_id,
        event_details=event_details,
        raw_payload=raw_payload,
    )
    if not tuple(requirements()):
        # before any statement (and before the advisory lock): a plan with no requirement would judge nothing
        raise ValueError("apply_foundry_combat_sync needs at least one authorization requirement")
    lock_params = {"a": str(external_system_id), "b": external_operation_id}

    # Everything below — the claim, work, and (on failure) fail steps — runs
    # on this one connection, never on a second connection pulled from the
    # pool while it holds the advisory lock. See this module's docstring
    # for the pool-deadlock this avoids.
    lock_connection = engine.connect()
    try:
        lock_connection.execute(
            text("SELECT pg_advisory_lock(hashtext(:a), hashtext(:b))"), lock_params
        )
        lock_connection.commit()

        # Step 1: claim. Always committed before any domain work starts. R01 E3: judged by its own final check.
        with _planned_transaction(
            lock_connection,
            actor_user_id=actor_user_id,
            campaign_id=campaign_id,
            requirements=requirements,
            state=_PlannedState(),
        ):
            existing = _find_existing_sync_job(
                lock_connection,
                external_system_id=external_system_id,
                external_operation_id=external_operation_id,
            )
            if existing is not None:
                _require_job_in_campaign(
                    lock_connection,
                    target_encounter_id=existing.target_encounter_id,
                    campaign_id=campaign_id,
                )
                if existing.payload_jsonb != payload:
                    raise ConflictingSyncPayloadError(
                        f"external_operation_id {external_operation_id!r} on external system "
                        f"{external_system_id} was already used with a different payload"
                    )
                if existing.status == "completed":
                    combat_result = _reconstruct_combat_result(
                        lock_connection,
                        resulting_event_id=existing.resulting_event_id,
                        resulting_encounter_turn_id=existing.resulting_encounter_turn_id,
                    )
                    return ApplyFoundryCombatSyncResult(
                        sync_job_id=existing.sync_job_id,
                        combat_result=combat_result,
                        replayed=True,
                    )
                # 'failed', or a crashed 'in_progress' left behind by a session that died
                # before completing (the advisory lock does not survive that) — retry under
                # the same sync_jobs row rather than treat either as an error.
                sync_job_id = existing.sync_job_id
                lock_connection.execute(
                    text("""
                        UPDATE integration.sync_jobs
                        SET status = 'in_progress', error_message = NULL, updated_at = now()
                        WHERE sync_job_id = :job
                    """),
                    {"job": sync_job_id},
                )
            else:
                sync_job_id = _insert_sync_job(
                    lock_connection,
                    external_system_id=external_system_id,
                    direction="inbound",
                    job_type="combat_turn",
                    target_encounter_id=encounter_id,
                    external_operation_id=external_operation_id,
                    payload=payload,
                )

        # Step 2: work. The domain mutation and its completion bookkeeping
        # commit or roll back together — see this module's docstring. R01 E3: its own final check is the
        # last statement before COMMIT.
        work = _PlannedState()
        try:
            with _planned_transaction(
                lock_connection,
                actor_user_id=actor_user_id,
                campaign_id=campaign_id,
                requirements=requirements,
                state=work,
            ):
                combat_result = _resolve_combat_turn_impl(
                    lock_connection,
                    encounter_id=encounter_id,
                    round_number=round_number,
                    turn_order=turn_order,
                    actor_entity_id=actor_entity_id,
                    world_time_id=world_time_id,
                    action_kind=action_kind,
                    target_entity_id=target_entity_id,
                    item_instance_id=item_instance_id,
                    spell_id=spell_id,
                    hit=hit,
                    damage_amount=damage_amount,
                    damage_type_id=damage_type_id,
                    resulting_condition_id=resulting_condition_id,
                    interaction_type_code=interaction_type_code,
                    campaign_id=campaign_id,
                    session_id=session_id,
                    event_details=event_details,
                    actor_user_id=actor_user_id,
                )
                _complete_sync_job(
                    lock_connection,
                    sync_job_id=sync_job_id,
                    external_system_id=external_system_id,
                    target_encounter_id=encounter_id,
                    target_entity_id=None,
                    resulting_event_id=combat_result.event_id,
                    resulting_encounter_turn_id=combat_result.encounter_turn_id,
                )
        except Exception as exc:
            # Step 3: fail. Only reached once step 2 has fully rolled back, and not when step 2's final
            # authorization check refused (R01 E3, decision E3-D2): nothing durable for a lapsed request.
            if not work.final_refused:
                fail = _PlannedState()
                try:
                    with _planned_transaction(
                        lock_connection,
                        actor_user_id=actor_user_id,
                        campaign_id=campaign_id,
                        requirements=requirements,
                        state=fail,
                    ):
                        _fail_sync_job(
                            lock_connection, sync_job_id=sync_job_id, error_message=str(exc)
                        )
                except Exception as fail_exc:
                    if fail.final_refused:
                        # R01 E3-D5: the failure bookkeeping is itself judged. A lapse refuses it: nothing
                        # is recorded (the job stays `in_progress`, retryable), and the caller gets the
                        # refusal, not the domain error, which an unauthorized caller must not see.
                        raise fail_exc from None
                    # A failure recording the failure must never replace the original domain
                    # exception — the caller needs to see what step 2 actually raised, not a
                    # secondary bookkeeping error.
            raise

        return ApplyFoundryCombatSyncResult(
            sync_job_id=sync_job_id, combat_result=combat_result, replayed=False
        )
    finally:
        # See _release_lock_connection()'s own docstring for the full
        # unlock/invalidate/detach state machine and why nothing in it can
        # mask an exception already propagating from the try block above.
        _release_lock_connection(lock_connection, lock_params)
