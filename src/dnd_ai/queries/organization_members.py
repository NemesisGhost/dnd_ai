"""The members of one organization, audience-filtered (Phase 15 checkpoint 15.3A-2b, D-19).

An office is a membership's `role` and `rank` (decision D-19, option a: no vacancy table). A reader
who cannot edit canon sees a member only when the membership is active and public and the member
is independently discoverable to them (the rule every relationship read applies); an editor sees
every stint, private and archived ones included, with a flag for each. The organization's
current operational status rides along.

A withheld membership leaves no trace in the result: no row, count, name or placeholder. Because an
office exists only on its membership, an office whose holder is withheld is not shown either, and
nothing here can say an office is vacant. Each row carries where the caller's timeline clock sits
against its period (`period_status`, the same derivation the character reader uses) and the World
category of its member, from which the route decides whether the name may link.
"""

import json
import uuid
from dataclasses import dataclass, field

from sqlalchemy import Connection, text

from dnd_ai.domain.event_corrections import CORRECTING_EVENT_TYPE
from dnd_ai.domain.relationship_authoring import relationship_period_status

from .campaign_clock import clock_display, resolve_effective_clock, world_time_point
from .world_explorer import (
    WorldEntityVisibility,
    discoverable_entity_names,
    world_category_for_type_code,
)


@dataclass(frozen=True)
class MemberRow:
    relationship_id: uuid.UUID
    member_entity_id: uuid.UUID
    member_name: str
    member_type_code: str
    role: str | None
    rank: str | None
    is_public: bool
    started: str
    ended: str | None
    current: bool
    lifecycle_status: str
    row_version: int
    period_status: str
    category: str | None


@dataclass(frozen=True)
class OrganizationMembers:
    organization_id: uuid.UUID
    status: str | None
    # The world time the latest recorded status takes effect at, and whether that is still after the
    # route campaign's clock. The status itself is not projected to the clock.
    status_effective: str | None
    status_takes_effect_later: bool
    members: list[MemberRow] = field(default_factory=list)
    status_choices: list[tuple[str, str]] = field(default_factory=list)
    as_of: str | None = None
    """The caller's effective timeline clock as display text, or `None` when it is unset."""


@dataclass(frozen=True)
class LatestStatus:
    """The status most recently recorded for an organization, and when it takes effect."""

    code: str | None
    effective: str | None
    takes_effect_later: bool


def read_latest_status(
    connection: Connection,
    *,
    timeline_id: uuid.UUID,
    organization_id: uuid.UUID,
    clock_key: int | None,
) -> LatestStatus:
    """`clock_key` is the sort key of the reading campaign's resolved clock, `None` without one."""
    status = connection.execute(
        text("""
            SELECT st.code, e.world_time_id, et.code AS event_type
            FROM campaign.organization_state os
            JOIN campaign.organization_statuses st
              ON st.organization_status_id = os.organization_status_id
            LEFT JOIN narrative.events e ON e.event_id = os.last_event_id
            LEFT JOIN narrative.event_types et ON et.event_type_id = e.event_type_id
            WHERE os.timeline_id = :t AND os.organization_id = :o
        """),
        {"t": timeline_id, "o": organization_id},
    ).one_or_none()
    effective_id = None if status is None else status.world_time_id
    if status is not None and status.event_type == CORRECTING_EVENT_TYPE:
        # The restored status takes effect when the record that set it says, not at the time of the
        # event that was corrected.
        effective_id = connection.execute(
            text("""
                SELECT e.world_time_id
                FROM narrative.event_effects f
                JOIN narrative.events e ON e.event_id = f.event_id
                JOIN narrative.event_statuses es ON es.event_status_id = e.event_status_id
                JOIN narrative.event_types et ON et.event_type_id = e.event_type_id
                WHERE e.timeline_id = :t AND f.target_entity_id = :o
                  AND f.target_component = 'organization_status_id'
                  AND f.new_value = CAST(:status AS jsonb)
                  AND es.code = 'recorded' AND et.code <> :correction
                ORDER BY e.created_at DESC, e.event_id
                LIMIT 1
            """),
            {
                "t": timeline_id,
                "o": organization_id,
                "status": json.dumps(str(status.code)),
                "correction": CORRECTING_EVENT_TYPE,
            },
        ).scalar()
    effective: str | None = None
    takes_effect_later = False
    if effective_id is not None:
        effective = clock_display(connection, effective_id)
        takes_effect_later = (
            clock_key is not None and world_time_point(connection, effective_id)[0] > clock_key
        )
    return LatestStatus(
        code=None if status is None else str(status.code),
        effective=effective,
        takes_effect_later=takes_effect_later,
    )


def list_organization_members(
    connection: Connection,
    *,
    organization_id: uuid.UUID,
    world_id: uuid.UUID,
    timeline_id: uuid.UUID,
    visibility: WorldEntityVisibility,
    include_private: bool,
) -> OrganizationMembers | None:
    """`None` when the entity is not an organization of this world."""
    exists = connection.execute(
        text("""
            SELECT 1 FROM world.organizations o JOIN core.entities e ON e.entity_id = o.organization_id
            WHERE o.organization_id = :o AND e.world_id = :w
        """),
        {"o": organization_id, "w": world_id},
    ).scalar()
    if exists is None:
        return None
    rows = connection.execute(
        text("""
            SELECT m.relationship_id, m.member_entity_id, e.canonical_name, et.code AS member_type,
                   m.role, m.rank, m.is_public, m.effective_from_world_time_id,
                   m.effective_to_world_time_id, ls.code AS lifecycle, r.row_version,
                   sw.sort_key AS start_key, ew.sort_key AS end_key
            FROM world.organization_memberships m
            JOIN world.relationships r ON r.relationship_id = m.relationship_id
            JOIN core.lifecycle_statuses ls ON ls.lifecycle_status_id = r.lifecycle_status_id
            JOIN core.entities e ON e.entity_id = m.member_entity_id
            JOIN core.entity_types et ON et.entity_type_id = e.entity_type_id
            LEFT JOIN core.world_times sw ON sw.world_time_id = m.effective_from_world_time_id
            LEFT JOIN core.world_times ew ON ew.world_time_id = m.effective_to_world_time_id
            WHERE m.organization_id = :o
            ORDER BY lower(m.membership_period), lower(e.canonical_name), m.relationship_id
        """),
        {"o": organization_id},
    ).all()
    # P15-C13-S02-T03 correction F-3/C-3: a reader's member names come from the statement that decides discoverability
    # (the player-character gate embedded), not from the earlier member read.
    discoverable: dict[uuid.UUID, str] | None = (
        None
        if include_private
        else discoverable_entity_names(
            connection,
            [r.member_entity_id for r in rows],
            world_id=world_id,
            timeline_id=timeline_id,
            visibility=visibility,
        )
    )
    clock = resolve_effective_clock(connection, timeline_id=timeline_id)
    clock_key = None if clock is None else clock.sort_key
    members: list[MemberRow] = []
    for r in rows:
        if not include_private and (
            str(r.lifecycle) != "active"
            or not r.is_public
            or r.member_entity_id not in (discoverable or {})
        ):
            continue
        members.append(
            MemberRow(
                relationship_id=r.relationship_id,
                member_entity_id=r.member_entity_id,
                member_name=(
                    str(r.canonical_name)
                    if discoverable is None
                    else discoverable[r.member_entity_id]
                ),
                member_type_code=str(r.member_type),
                role=r.role,
                rank=r.rank,
                is_public=bool(r.is_public),
                started=world_time_point(connection, r.effective_from_world_time_id)[1],
                ended=(
                    None
                    if r.effective_to_world_time_id is None
                    else world_time_point(connection, r.effective_to_world_time_id)[1]
                ),
                current=r.effective_to_world_time_id is None and str(r.lifecycle) == "active",
                lifecycle_status=str(r.lifecycle),
                row_version=int(r.row_version),
                period_status=relationship_period_status(r.start_key, r.end_key, clock_key),
                category=world_category_for_type_code(str(r.member_type)),
            )
        )
    latest = read_latest_status(
        connection, timeline_id=timeline_id, organization_id=organization_id, clock_key=clock_key
    )
    choices: list[tuple[str, str]] = []
    if include_private:
        choices = [
            (str(c.code), str(c.display_name))
            for c in connection.execute(
                text(
                    "SELECT code, display_name FROM campaign.organization_statuses "
                    "ORDER BY sort_order, code"
                )
            )
        ]
    return OrganizationMembers(
        organization_id=organization_id,
        status=latest.code,
        status_effective=latest.effective,
        status_takes_effect_later=latest.takes_effect_later,
        members=members,
        status_choices=choices,
        as_of=None if clock is None else clock.display,
    )
