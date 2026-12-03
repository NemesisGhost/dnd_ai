"""Read a player character's authoring delegations (P15-C13-S02-T02).

The route requires campaign `canon.edit` on the route campaign. A caller who holds `world.canon.review` on the
character's world (a steward who may grant and revoke) sees the character's delegations to every campaign; any other
route `canon.edit` holder sees only those to the route campaign. Live and revoked rows are both listed, newest
first. Nothing here decides authoring (the P15-C13-S02-T03 cutover does). No lock.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import Connection, text

from dnd_ai.domain.authoring_delegations import AuthoringDelegationTargetNotPlayerCharacterError
from dnd_ai.domain.errors import DomainAuthorizationError


class AuthoringDelegationCharacterNotFoundError(DomainAuthorizationError):
    """No character with that id on the route campaign's world: the same 404 as a missing one."""


@dataclass(frozen=True)
class DelegationView:
    character_authoring_delegation_id: uuid.UUID
    campaign_id: uuid.UUID
    operation: str
    reason: str
    granted_by_user_id: uuid.UUID
    granted_at: datetime
    revoked_by_user_id: uuid.UUID | None
    revoked_at: datetime | None

    @property
    def live(self) -> bool:
        return self.revoked_at is None


def list_character_authoring_delegations(
    connection: Connection,
    *,
    world_id: uuid.UUID,
    character_id: uuid.UUID,
    campaign_id: uuid.UUID | None,
) -> list[DelegationView]:
    """Every delegation of the player character, or only those to `campaign_id` when it is given."""
    character = connection.execute(
        text("""
            SELECT et.code AS entity_type_code,
                   EXISTS (SELECT 1 FROM character.player_characters pc
                           WHERE pc.player_character_id = e.entity_id) AS is_player_character
            FROM core.entities e
            JOIN core.entity_types et ON et.entity_type_id = e.entity_type_id
            JOIN character.characters c ON c.character_id = e.entity_id
            WHERE e.entity_id = :c AND e.world_id = :w
        """),
        {"c": character_id, "w": world_id},
    ).one_or_none()
    if character is None:
        raise AuthoringDelegationCharacterNotFoundError(f"character {character_id} not found")
    if character.entity_type_code != "player_character" or not character.is_player_character:
        raise AuthoringDelegationTargetNotPlayerCharacterError(f"{character_id} is not a PC")
    rows = connection.execute(
        text("""
            SELECT d.character_authoring_delegation_id, d.campaign_id, o.code AS operation, d.reason,
                   d.granted_by_user_id, d.granted_at, d.revoked_by_user_id, d.revoked_at
            FROM character.character_authoring_delegations d
            JOIN character.authoring_operations o
              ON o.authoring_operation_id = d.authoring_operation_id
            WHERE d.character_id = :c
              AND (CAST(:a AS uuid) IS NULL OR d.campaign_id = CAST(:a AS uuid))
            ORDER BY d.granted_at DESC, d.character_authoring_delegation_id
        """),
        {"c": character_id, "a": campaign_id},
    )
    return [
        DelegationView(
            character_authoring_delegation_id=r.character_authoring_delegation_id,
            campaign_id=r.campaign_id,
            operation=r.operation,
            reason=r.reason,
            granted_by_user_id=r.granted_by_user_id,
            granted_at=r.granted_at,
            revoked_by_user_id=r.revoked_by_user_id,
            revoked_at=r.revoked_at,
        )
        for r in rows
    ]
