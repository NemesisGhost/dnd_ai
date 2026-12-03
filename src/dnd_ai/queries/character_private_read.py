"""The private read of one player character, authorized and disclosed by one statement (P15-C13-S02-T03 correction F-3).

ADR 0021 §4.4, OD-C13-2 and owner clarification 1: a player character's private side (its authoring view, lifecycle
panel, revisions, revision comparison and provenance) is readable through campaign C by a caller holding C's current
`canon.edit` and stewardship (`world.canon.read_private`), a live delegation of the character to C, or, before the
character's first publication, the origin campaign C (or, once submitted, a world private reader through any campaign).

**One statement.** `gated_private_read` embeds the R01 authority statement (`build_authority_statement`: the caller's
access to C, the world authority and the authoring subject: the live delegations to C and the canon status) as a
materialized CTE, reads the character's immutable origin, and reads every protected part of the surface **in the same
statement**: one MVCC snapshot, one `t_auth`. The parts are returned only when that statement's own authority allows the
private read (`dnd_ai.domain.authoring_responsibility.decide_player_character_action`, `READ_PRIVATE`); otherwise the
caller gets nothing, the not-found answer of an unknown id. So a revocation, a lapse of the caller's campaign authority
or the first publication committed before the statement refuses; one committed after it does not retract a read that
statement already authorized (the established statement-snapshot ordering). No earlier check is relied on.

Statements a surface runs **after** the gated statement read only what the protected parts already determined (other
records' references and the precondition reasons of the action previews), never the character's private fields.
"""

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from types import SimpleNamespace
from typing import Any

from sqlalchemy import Connection, text

from dnd_ai.domain.access import (
    FRESH_INSTANT,
    AccessContext,
    AuthoritySnapshot,
    build_authority_statement,
)
from dnd_ai.domain.authoring_responsibility import (
    READ_PRIVATE,
    Decision,
    decide_player_character_action,
)
from dnd_ai.domain.world_authority import WORLD_CANON_READ_PRIVATE

from .character_authoring import world_capabilities

CANON_EDIT = "canon.edit"


@dataclass(frozen=True)
class Part:
    """One protected part of a surface: a `SELECT` (its own binds, none named like the authority statement's), read as
    one row (`many=False`, `None` when absent) or every row in the `SELECT`'s order. `datetimes` and `uuids` name the
    columns to restore from their JSON text."""

    name: str
    sql: str
    many: bool = False
    datetimes: frozenset[str] = frozenset()
    uuids: frozenset[str] = frozenset()


def _restore(part: Part, value: Mapping[str, Any]) -> SimpleNamespace:
    row = dict(value)
    for column in part.datetimes:
        if row.get(column) is not None:
            row[column] = datetime.fromisoformat(str(row[column]))
    for column in part.uuids:
        if row.get(column) is not None:
            row[column] = uuid.UUID(str(row[column]))
    return SimpleNamespace(**row)


def run_parts(
    connection: Connection, parts: Sequence[Part], params: Mapping[str, Any]
) -> dict[str, Any]:
    """The same parts as separate statements, for a record that is not governed per character (its authority is the
    world capability the route already required). Rows keep their driver types."""
    out: dict[str, Any] = {}
    for part in parts:
        result = connection.execute(text(part.sql), dict(params))
        out[part.name] = result.all() if part.many else result.one_or_none()
    return out


def private_read_allowed(
    snapshot: AuthoritySnapshot, *, campaign_id: uuid.UUID, origin_campaign_id: uuid.UUID | None
) -> bool:
    """The private-read decision over one statement's snapshot: the caller's current route-campaign `canon.edit` (an
    active membership, campaign, world and account, as the access component reads them) and the per-character rule."""
    access = snapshot.access
    if access is None or not access.has_capability(CANON_EDIT):
        return False
    return (
        decide_player_character_action(
            READ_PRIVATE,
            route_campaign_id=campaign_id,
            world_capabilities=world_capabilities(snapshot.world_authority),
            live_operations=snapshot.authoring_operations or frozenset(),
            origin_campaign_id=origin_campaign_id,
            canon_status=snapshot.authoring_subject_canon_status,
        )
        is Decision.ALLOW
    )


@dataclass(frozen=True)
class GatedRead:
    """`parts` when the statement authorized the private read, else `None`. `world_private_reader` is whether the same
    statement shows the caller's `world.canon.read_private` on the world (with campaign `canon.edit`): a route whose
    other records need it answers a refusal as it answers an unknown id for that caller (404 for a holder, 403
    otherwise), so a hidden player character's existence is not disclosed."""

    parts: dict[str, Any] | None
    world_private_reader: bool
    #: The statement's own authority snapshot (for a linked record's grant rule, judged on the same statement).
    snapshot: AuthoritySnapshot | None = None


def gated_private_read(
    connection: Connection,
    *,
    access: AccessContext,
    world_id: uuid.UUID,
    character_id: uuid.UUID,
    parts: Sequence[Part],
    params: Mapping[str, Any],
) -> dict[str, Any] | None:
    """Authorize and read `parts` of player character `character_id` in one statement (module docstring). `None` when
    that statement does not authorize the caller's private read."""
    return gated_private_read_result(
        connection,
        access=access,
        world_id=world_id,
        character_id=character_id,
        parts=parts,
        params=params,
    ).parts


def gated_private_read_result(
    connection: Connection,
    *,
    access: AccessContext,
    world_id: uuid.UUID,
    character_id: uuid.UUID,
    parts: Sequence[Part],
    params: Mapping[str, Any],
) -> GatedRead:
    """`gated_private_read`, also reporting the caller's world private-read standing from the same statement."""
    statement = build_authority_statement(
        user_id=access.user_id,
        campaign_id=access.campaign_id,
        timeline_id=access.timeline_id,
        world_id=world_id,
        authoring_subject_id=character_id,
        as_of=FRESH_INSTANT,
    )
    clash = set(params) & set(statement.parameters)
    if clash:
        raise ValueError(f"part binds collide with the authority statement's: {sorted(clash)}")
    columns = []
    for part in parts:
        if part.many:
            columns.append(
                f"(SELECT COALESCE(json_agg(to_json(p)), CAST('[]' AS json)) FROM ({part.sql}) p)"
                f" AS part_{part.name}"
            )
        else:
            columns.append(f"(SELECT to_json(p) FROM ({part.sql}) p) AS part_{part.name}")
    sql = (
        f"WITH auth AS MATERIALIZED (\n{statement.sql}\n)\n"
        "SELECT auth.*,\n"
        "       (SELECT o.origin_campaign_id FROM character.character_authoring_origins o\n"
        "         WHERE o.character_id = :authoring_subject_id) AS gate_origin,\n       "
        + ",\n       ".join(columns)
        + "\nFROM auth"
    )
    row = connection.execute(text(sql), {**statement.parameters, **dict(params)}).mappings().one()
    snapshot = statement.snapshot(row)
    origin = row["gate_origin"]
    reader = (
        snapshot.access is not None
        and snapshot.access.has_capability(CANON_EDIT)
        and WORLD_CANON_READ_PRIVATE in world_capabilities(snapshot.world_authority)
    )
    if not private_read_allowed(
        snapshot,
        campaign_id=access.campaign_id,
        origin_campaign_id=None if origin is None else uuid.UUID(str(origin)),
    ):
        return GatedRead(parts=None, world_private_reader=reader, snapshot=snapshot)
    out: dict[str, Any] = {}
    for part in parts:
        value = row[f"part_{part.name}"]
        if part.many:
            out[part.name] = [_restore(part, item) for item in (value or [])]
        else:
            out[part.name] = None if value is None else _restore(part, value)
    return GatedRead(parts=out, world_private_reader=reader, snapshot=snapshot)


def is_player_character(
    connection: Connection, *, world_id: uuid.UUID, entity_id: uuid.UUID
) -> bool:
    """Whether `entity_id` is a player character of `world_id` (unlocked: an entity's type never changes)."""
    return bool(
        connection.execute(
            text("""
                SELECT EXISTS (
                    SELECT 1 FROM core.entities e
                    JOIN core.entity_types et ON et.entity_type_id = e.entity_type_id
                    WHERE e.entity_id = :e AND e.world_id = :w AND et.code = 'player_character'
                )
            """),
            {"e": entity_id, "w": world_id},
        ).scalar()
    )
