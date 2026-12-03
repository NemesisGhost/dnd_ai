"""Facts of the per-character authoring rule for player characters (P15-C13-S02-T03; ADR 0021 §4.2-§4.4).

Read-only helpers shared by the commands (`dnd_ai.commands.character_authoring`, under the character's lock) and the
read side (`dnd_ai.api.access`, fresh). The type and the origin of a character never change (entity-type-change
protection; the origin row's immutability trigger, and it is removed only with its draft); the canon status and the
live delegations are what a caller locks or re-reads.
"""

import uuid
from dataclasses import dataclass

from sqlalchemy import Connection, text

from dnd_ai.domain.authoring_responsibility import allowed_actions
from dnd_ai.domain.world_authority import (
    WORLD_CANON_EDIT,
    WORLD_CANON_READ_PRIVATE,
    WORLD_CANON_REVIEW,
    WorldAuthority,
)
from dnd_ai.queries.world_authority import resolve_world_authority

PLAYER_CHARACTER = "player_character"

_CAPABILITIES = (WORLD_CANON_READ_PRIVATE, WORLD_CANON_EDIT, WORLD_CANON_REVIEW)


@dataclass(frozen=True)
class CharacterFacts:
    """A player character's immutable origin and its canon status (`None`: the row no longer exists)."""

    character_id: uuid.UUID
    origin_campaign_id: uuid.UUID | None
    canon_status: str | None


def world_capabilities(authority: WorldAuthority | None) -> frozenset[str]:
    if authority is None:
        return frozenset()
    return frozenset(c for c in _CAPABILITIES if authority.has_capability(c))


def player_character_facts(
    connection: Connection, *, world_id: uuid.UUID, character_id: uuid.UUID
) -> CharacterFacts | None:
    """The facts of `character_id` when it is a player character of `world_id`, else `None`. Unlocked: the type and the
    origin never change; the caller locks the row before relying on the status."""
    row = connection.execute(
        text("""
            SELECT cs.code AS canon_status, o.origin_campaign_id
            FROM core.entities e
            JOIN core.entity_types et ON et.entity_type_id = e.entity_type_id
            JOIN core.canon_statuses cs ON cs.canon_status_id = e.canon_status_id
            LEFT JOIN character.character_authoring_origins o ON o.character_id = e.entity_id
            WHERE e.entity_id = :e AND e.world_id = :w AND et.code = :pc
        """),
        {"e": character_id, "w": world_id, "pc": PLAYER_CHARACTER},
    ).one_or_none()
    if row is None:
        return None
    return CharacterFacts(
        character_id=character_id,
        origin_campaign_id=row.origin_campaign_id,
        canon_status=str(row.canon_status),
    )


def deleted_player_character_facts(
    connection: Connection,
    *,
    world_id: uuid.UUID,
    character_id: uuid.UUID,
    actor_user_id: uuid.UUID,
) -> CharacterFacts | None:
    """For the replay of a delete-draft only (R01 S3-R1): the player character this actor deleted, with the origin
    `delete_draft_entity` recorded in its audit row (OD-C13-6). `None` when the actor deleted no such player character."""
    row = connection.execute(
        text("""
            SELECT cl.changed_fields -> 'authoring_origin' ->> 'origin_campaign_id' AS origin
            FROM audit.change_log cl
            JOIN audit.change_actions ca ON ca.change_action_id = cl.change_action_id
            WHERE ca.code = 'deleted'
              AND cl.command_name = 'delete_draft_entity'
              AND cl.record_id = :e
              AND cl.actor_user_id = :a
              AND cl.world_id = :w
              AND cl.changed_fields ->> 'entity_type_code' = :pc
            ORDER BY cl.change_log_id DESC
            LIMIT 1
        """),
        {"e": character_id, "a": actor_user_id, "w": world_id, "pc": PLAYER_CHARACTER},
    ).one_or_none()
    if row is None:
        return None
    return CharacterFacts(
        character_id=character_id,
        origin_campaign_id=None if row.origin is None else uuid.UUID(row.origin),
        canon_status=None,
    )


def live_operations(
    connection: Connection, *, character_id: uuid.UUID, campaign_id: uuid.UUID
) -> frozenset[str]:
    """The operation codes of the character's live delegations to `campaign_id`."""
    return frozenset(
        connection.execute(
            text("""
                SELECT ao.code
                FROM character.character_authoring_delegations d
                JOIN character.authoring_operations ao
                  ON ao.authoring_operation_id = d.authoring_operation_id
                WHERE d.character_id = :c AND d.campaign_id = :campaign AND d.revoked_at IS NULL
            """),
            {"c": character_id, "campaign": campaign_id},
        ).scalars()
    )


def character_allowed_actions(
    connection: Connection,
    *,
    user_id: uuid.UUID,
    campaign_id: uuid.UUID,
    world_id: uuid.UUID,
    facts: CharacterFacts,
) -> frozenset[str]:
    """Every action the caller holds on the character through `campaign_id` (a caller already known to hold the
    campaign's `canon.edit`): the read side's private-read check and the portal's eligibility flags."""
    return allowed_actions(
        route_campaign_id=campaign_id,
        world_capabilities=world_capabilities(
            resolve_world_authority(connection, user_id=user_id, world_id=world_id)
        ),
        live_operations=live_operations(
            connection, character_id=facts.character_id, campaign_id=campaign_id
        ),
        origin_campaign_id=facts.origin_campaign_id,
        canon_status=facts.canon_status,
    )
