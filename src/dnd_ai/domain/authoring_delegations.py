"""Granting and revoking player-character authoring delegations (P15-C13-S02-T02; ADR 0021 §4.2-§4.3, OD-5,
OD-C13-8).

A delegation lets one campaign's `canon.edit` holders perform exactly one authoring operation on one player
character without the world capability. T02 only **stores** delegations: nothing reads them to decide authoring
until the P15-C13-S02-T03 cutover.

Authority (§4.3, OD-5): granting or revoking needs world `world.canon.review` on the character's world **and**
`canon.edit` on the route campaign, which is also the delegated campaign. Delegating an operation also needs the
matching world capability, so nobody delegates more than they hold:

- `identity_edit`, `lifecycle_submit`, `build_create_campaign_scoped` need `world.canon.edit`;
- `lifecycle_publish`, `lifecycle_archive_restore` need `world.canon.review`.

Player characters only (OD-C13-8): an NPC stays stewardship-only. The operation codes are closed
(`AUTHORING_OPERATIONS`). Pure: no database, no I/O.
"""

from collections.abc import Iterable, Mapping
from types import MappingProxyType
from typing import Final

from .authoring_responsibility import (
    AUTHORING_OPERATIONS,
    BUILD_CREATE_CAMPAIGN_SCOPED,
    IDENTITY_EDIT,
    LIFECYCLE_ARCHIVE_RESTORE,
    LIFECYCLE_PUBLISH,
    LIFECYCLE_SUBMIT,
)
from .errors import DomainAuthorizationError, SafeMessageError
from .world_authority import WORLD_CANON_EDIT, WORLD_CANON_REVIEW

GRANT_COMMAND_NAME: Final = "grant_character_authoring_delegation"
REVOKE_COMMAND_NAME: Final = "revoke_character_authoring_delegation"

#: The world capability every grant and revoke needs (§4.3), registered first.
DELEGATION_AUTHORITY: Final = WORLD_CANON_REVIEW

#: The world capability a granter must hold to delegate each operation (§4.3: nobody delegates more than they hold).
OPERATION_WORLD_CAPABILITY: Final[Mapping[str, str]] = MappingProxyType(
    {
        IDENTITY_EDIT: WORLD_CANON_EDIT,
        LIFECYCLE_SUBMIT: WORLD_CANON_EDIT,
        BUILD_CREATE_CAMPAIGN_SCOPED: WORLD_CANON_EDIT,
        LIFECYCLE_PUBLISH: WORLD_CANON_REVIEW,
        LIFECYCLE_ARCHIVE_RESTORE: WORLD_CANON_REVIEW,
    }
)
assert set(OPERATION_WORLD_CAPABILITY) == set(AUTHORING_OPERATIONS)

REASON_MAX_LENGTH: Final = 1000


class AuthoringDelegationTargetNotPlayerCharacterError(SafeMessageError):
    """The character is not a player character. Delegation applies to player characters only (OD-C13-8); NPC
    authoring stays with the world's stewards. A 409: a caller who reaches this check already holds the world's
    review authority and can see the character."""

    safe_status_code = 409
    safe_error_code = "authoring_delegation_requires_player_character"
    safe_message = "Authoring can be delegated only for player characters."


class AuthoringDelegationNotFoundError(DomainAuthorizationError):
    """No delegation with that id exists for this character and this route campaign: the same 404 as an unknown
    id, so a delegation of another campaign is not disclosed."""


class AuthoringDelegationReasonError(SafeMessageError):
    safe_error_code = "validation_failed"
    safe_message = f"A reason of 1 to {REASON_MAX_LENGTH} characters is required."


def required_world_capabilities(operations: Iterable[str]) -> tuple[str, ...]:
    """The world capabilities a grant of `operations` needs, in the fixed registration order: the delegation
    authority first, then `world.canon.edit` when any operation needs it. Raises `KeyError` for a code outside
    the closed set (the request model refuses one first)."""
    needed = {OPERATION_WORLD_CAPABILITY[operation] for operation in operations}
    ordered = [DELEGATION_AUTHORITY]
    if WORLD_CANON_EDIT in needed:
        ordered.append(WORLD_CANON_EDIT)
    return tuple(ordered)


def normalize_operations(operations: Iterable[str]) -> tuple[str, ...]:
    """The requested operations, de-duplicated, in `AUTHORING_OPERATIONS` order. Raises `KeyError` for an
    unknown code."""
    requested = set(operations)
    unknown = requested - set(AUTHORING_OPERATIONS)
    if unknown:
        raise KeyError(sorted(unknown))
    return tuple(operation for operation in AUTHORING_OPERATIONS if operation in requested)


def normalize_reason(reason: str) -> str:
    cleaned = reason.strip()
    if not 1 <= len(cleaned) <= REASON_MAX_LENGTH:
        raise AuthoringDelegationReasonError("reason length")
    return cleaned
