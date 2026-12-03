"""The read-only per-character authoring manifest (P15-C13-S01-T02; ADR 0021 §4.5 and §8.1).

`build_manifest` reads one snapshot and describes every `character.characters` row on every world:
identity and markers, evidence (cited, never used to decide), the **prior** access of every operation
the post-cutover rule could change, what P15-C13-S02 would write (a `pending` legacy exception for
each player character), and ambiguity flags. It writes nothing and infers nothing: creator, subtype,
first campaign, `player_user_id` and audit are evidence only.

**Prior access is computed only through the production resolvers** (plan RC-7):
`resolve_access_context` (campaign `canon.edit`), `resolve_world_authority` (world capabilities),
`record_authoring` (edit and private read) and `lifecycle_world_capability` (each lifecycle action).
Build creation needs campaign `canon.edit` alone (`lock_operation_scope`). A principal is reported
whatever the campaign's lifecycle: an archived campaign is a latent principal, listed with its
lifecycle, and `future_campaigns_on_world` stands for campaigns not yet created (RC-8). Whether a
mutating command would succeed *now* additionally needs the world, the campaign and the account to
be active; the manifest carries those lifecycles so the parity test (B3) can compare.

**The snapshot is one `READ COMMITTED, READ ONLY` transaction with a bounded visibility check**
(owner decision recorded in plan §10.3, replacing the planned `REPEATABLE READ`): the production
resolver `resolve_access_context` refuses any isolation but `READ COMMITTED` (the R01 final-check
guarantee), so a repeatable-read snapshot cannot reuse it. `build_manifest` compares PostgreSQL's
`xmin:xmax:xip` snapshot representation before and after each build and returns only when that
representation is unchanged (repeated up to `DRIFT_ATTEMPTS` times, then refused). A source-row
writer gets a transaction ID when it first writes. If it commits during the build, its transaction
visibility transition changes the horizon and the body is discarded; a writer already active for
both checks stays invisible to each READ COMMITTED statement until it commits. This is not a detector
for every transaction begin/end: read-only transactions need not get a transaction ID, and unrelated
transaction-ID activity can conservatively trigger a retry or refusal. It also refuses a transaction
that is not read-only and a database whose revision is not the code's head. No credential, token or
email column is selected.
"""

import uuid
from collections import defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import Connection, Engine, text

from dnd_ai.domain.access import resolve_access_context
from dnd_ai.domain.authoring_responsibility import (
    BUILD_CREATE,
    LIFECYCLE_ACTIONS,
    MANIFEST_ACTIONS,
    READ_PRIVATE,
)
from dnd_ai.domain.content_authoring import UPDATE
from dnd_ai.domain.record_authoring import lifecycle_world_capability, record_authoring
from dnd_ai.domain.world_authority import (
    WORLD_CANON_EDIT,
    WORLD_CANON_READ_PRIVATE,
    WORLD_CANON_REVIEW,
    WorldAuthority,
)
from dnd_ai.queries.world_authority import resolve_world_authority

MANIFEST_FORMAT = "p15-c13-authoring-manifest/1"
TOOL_VERSION = "1"

_ALEMBIC_INI = Path(__file__).resolve().parents[3] / "database" / "alembic.ini"
_CANON_CAPABILITIES = (WORLD_CANON_READ_PRIVATE, WORLD_CANON_EDIT, WORLD_CANON_REVIEW)
_CONTROLLER_TYPES = ("primary_controller", "co_controller")


class ManifestRefusedError(Exception):
    """The transaction is not read-only, the database is not at the code's head, or the database
    changed while the manifest was built."""


def code_head_revision() -> str:
    heads = ScriptDirectory.from_config(Config(str(_ALEMBIC_INI))).get_heads()
    if len(heads) != 1:
        raise ManifestRefusedError(f"the code has {len(heads)} migration heads")
    return str(heads[0])


@contextmanager
def read_only_snapshot(engine: Engine) -> Iterator[Connection]:
    """One `READ COMMITTED, READ ONLY` transaction, always rolled back."""
    with engine.connect() as connection:
        connection = connection.execution_options(
            isolation_level="READ COMMITTED", postgresql_readonly=True
        )
        transaction = connection.begin()
        try:
            yield connection
        finally:
            transaction.rollback()


def _require_snapshot(connection: Connection) -> None:
    read_only = connection.execute(text("SHOW transaction_read_only")).scalar()
    isolation = connection.execute(text("SHOW transaction_isolation")).scalar()
    if read_only != "on" or isolation != "read committed":
        raise ManifestRefusedError(
            f"the manifest needs a READ COMMITTED, READ ONLY transaction "
            f"(got read_only={read_only}, isolation={isolation})"
        )
    database = connection.execute(text("SELECT version_num FROM core.alembic_version")).scalar()
    head = code_head_revision()
    if database != head:
        raise ManifestRefusedError(f"the database is at {database}, the code's head is {head}")


def _write_horizon(connection: Connection) -> str:
    """The current transaction-visibility snapshot (`xmin:xmax:xip`). A source writer's top-level XID
    is assigned on first write, and active XIDs appear in the snapshot. Equality compares this
    visibility representation; it does not mean no transaction of any kind began or ended."""
    return str(connection.execute(text("SELECT pg_current_snapshot()::text")).scalar())


def _ids(values: set[uuid.UUID]) -> list[str]:
    return sorted(str(v) for v in values)


def _capabilities(authority: WorldAuthority | None) -> list[str]:
    if authority is None:
        return []
    return sorted(c for c in _CANON_CAPABILITIES if authority.has_capability(c))


def _type_rule(entity_type_code: str, action: str) -> str | None:
    """The world capability `action` needs on a record of this type beyond campaign `canon.edit`,
    from the production rule: `None` when campaign `canon.edit` alone suffices."""
    if action == BUILD_CREATE:
        return None
    if action in LIFECYCLE_ACTIONS:
        return lifecycle_world_capability(entity_type_code, action)
    alone = record_authoring(
        entity_type_code=entity_type_code, has_campaign_canon_edit=True, authority=None
    )
    if action == UPDATE:
        return None if alone.can_edit else WORLD_CANON_EDIT
    assert action == READ_PRIVATE
    return None if alone.can_read_private else WORLD_CANON_READ_PRIVATE


def _user_holds(entity_type_code: str, action: str, authority: WorldAuthority | None) -> bool:
    """Whether a caller who holds campaign `canon.edit` may perform `action`, per the resolvers."""
    if action == BUILD_CREATE:
        return True
    if action in LIFECYCLE_ACTIONS:
        capability = lifecycle_world_capability(entity_type_code, action)
        return capability is None or (
            authority is not None and authority.has_capability(capability)
        )
    authoring = record_authoring(
        entity_type_code=entity_type_code, has_campaign_canon_edit=True, authority=authority
    )
    return authoring.can_edit if action == UPDATE else authoring.can_read_private


def _world_principals(connection: Connection, world_id: uuid.UUID) -> dict[str, Any]:
    """Campaigns on the world and the users who hold campaign `canon.edit` in at least one of them,
    each resolved through the production resolvers."""
    campaigns = connection.execute(
        text("""
            SELECT c.campaign_id, c.name, ls.code AS lifecycle, c.timeline_id, c.ruleset_version_id
            FROM campaign.campaigns c
            JOIN campaign.timelines t ON t.timeline_id = c.timeline_id
            JOIN core.lifecycle_statuses ls ON ls.lifecycle_status_id = c.lifecycle_status_id
            WHERE t.world_id = :w
        """),
        {"w": world_id},
    ).all()
    pairs = connection.execute(
        text("""
            SELECT DISTINCT cm.user_id, cm.campaign_id
            FROM security.campaign_memberships cm
            JOIN campaign.campaigns c ON c.campaign_id = cm.campaign_id
            JOIN campaign.timelines t ON t.timeline_id = c.timeline_id
            WHERE t.world_id = :w
        """),
        {"w": world_id},
    ).all()
    canon_edit: dict[uuid.UUID, set[uuid.UUID]] = defaultdict(set)
    for user_id, campaign_id in pairs:
        access = resolve_access_context(connection, user_id=user_id, campaign_id=campaign_id)
        if access is not None and access.has_capability("canon.edit"):
            canon_edit[user_id].add(campaign_id)
    authorities = {
        user_id: resolve_world_authority(connection, user_id=user_id, world_id=world_id)
        for user_id in canon_edit
    }
    accounts = {
        row.user_id: (row.display_name, row.account)
        for row in connection.execute(
            text("""
                SELECT u.user_id, u.display_name, ls.code AS account
                FROM security.users u
                JOIN core.lifecycle_statuses ls ON ls.lifecycle_status_id = u.lifecycle_status_id
                WHERE u.user_id = ANY(:users)
            """),
            {"users": list(canon_edit)},
        )
    }
    return {
        "campaigns": sorted(
            (
                {
                    "campaign_id": str(row.campaign_id),
                    "name": row.name,
                    "lifecycle": row.lifecycle,
                    "timeline_id": str(row.timeline_id),
                    "ruleset_version_id": str(row.ruleset_version_id),
                }
                for row in campaigns
            ),
            key=lambda c: c["campaign_id"],
        ),
        "users": sorted(
            (
                {
                    "user_id": str(user_id),
                    "display_name": accounts[user_id][0],
                    "account": accounts[user_id][1],
                    "canon_edit_campaigns": _ids(campaign_ids),
                    "world_capabilities": _capabilities(authorities[user_id]),
                }
                for user_id, campaign_ids in canon_edit.items()
            ),
            key=lambda u: u["user_id"],
        ),
        "_authorities": authorities,
        "_canon_edit": canon_edit,
    }


def _prior_access(
    entity_type_code: str,
    principals: dict[str, Any],
) -> dict[str, Any]:
    campaign_ids = [c["campaign_id"] for c in principals["campaigns"]]
    out: dict[str, Any] = {}
    for action in MANIFEST_ACTIONS:
        capability = _type_rule(entity_type_code, action)
        users = [
            str(user_id)
            for user_id in principals["_canon_edit"]
            if _user_holds(entity_type_code, action, principals["_authorities"][user_id])
        ]
        out[action] = {
            "world_capability": capability,
            "campaigns": campaign_ids if capability is None else [],
            "future_campaigns_on_world": capability is None,
            "users": sorted(users),
        }
    return out


_EVIDENCE_QUERIES: dict[str, str] = {
    "relationships": """
        SELECT mcr.character_id, cm.campaign_id, rt.code AS type_code, mcr.is_control_assignment,
               (mcr.revoked_at IS NULL AND (mcr.expires_at IS NULL OR mcr.expires_at > now())
                AND mcr.effective_to_world_time_id IS NULL) AS live
        FROM security.membership_character_relationships mcr
        JOIN security.campaign_memberships cm
          ON cm.campaign_membership_id = mcr.campaign_membership_id
        JOIN security.character_relationship_types rt
          ON rt.character_relationship_type_id = mcr.character_relationship_type_id
    """,
    "sessions": """
        SELECT sp.character_id, s.campaign_id, s.session_id
        FROM campaign.session_participants sp
        JOIN campaign.sessions s ON s.session_id = sp.session_id
    """,
    "encounters": """
        SELECT ep.participant_entity_id AS character_id, e.encounter_id, e.campaign_id, e.timeline_id
        FROM narrative.encounter_participants ep
        JOIN narrative.encounters e ON e.encounter_id = ep.encounter_id
        JOIN character.characters ch ON ch.character_id = ep.participant_entity_id
    """,
    "events": """
        SELECT ep.participant_entity_id AS character_id, ev.event_id, ev.timeline_id, ev.campaign_id
        FROM narrative.event_participants ep
        JOIN narrative.events ev ON ev.event_id = ep.event_id
        JOIN character.characters ch ON ch.character_id = ep.participant_entity_id
    """,
    "state_timelines": "SELECT character_id, timeline_id FROM campaign.character_state",
    "public_profiles": "SELECT character_id, campaign_id FROM campaign.character_public_profiles",
    "player_profiles": "SELECT character_id, campaign_id FROM campaign.character_player_profiles",
    "revelations": "SELECT character_id, campaign_id FROM security.character_revelations",
    "resource_grants": """
        SELECT character_id, campaign_id FROM security.resource_grants WHERE character_id IS NOT NULL
    """,
    "builds": "SELECT character_id FROM character.character_builds",
    "portrayal_versions": "SELECT npc_id AS character_id FROM character.npc_portrayal_profiles",
    "audit": """
        SELECT entity_id AS character_id, actor_user_id, command_name
        FROM audit.change_log
        WHERE entity_id IN (SELECT character_id FROM character.characters)
    """,
}


def _evidence(connection: Connection) -> dict[str, dict[uuid.UUID, list[Any]]]:
    found: dict[str, dict[uuid.UUID, list[Any]]] = {}
    for name, sql in _EVIDENCE_QUERIES.items():
        rows: dict[uuid.UUID, list[Any]] = defaultdict(list)
        for row in connection.execute(text(sql)):
            rows[row.character_id].append(row)
        found[name] = rows
    return found


def _s(value: object) -> str | None:
    return None if value is None else str(value)


def _by_campaign_counts(rows: list[Any]) -> dict[str, int]:
    counts: dict[str, int] = defaultdict(int)
    for row in rows:
        counts[str(row.campaign_id)] += 1
    return dict(sorted(counts.items()))


def _character_entry(
    row: Any,
    evidence: dict[str, dict[uuid.UUID, list[Any]]],
    *,
    prior_access: dict[str, Any],
    campaign_worlds: dict[str, str],
    timeline_worlds: dict[str, str],
    timeline_campaigns: dict[str, list[dict[str, str]]],
) -> dict[str, Any]:
    cid = row.character_id
    world = str(row.world_id)
    is_pc, is_npc = bool(row.is_pc), bool(row.is_npc)
    relationships = evidence["relationships"].get(cid, [])
    legacy = [r for r in relationships if not r.is_control_assignment]
    assignments = [r for r in relationships if r.is_control_assignment]

    def rel(r: Any) -> dict[str, Any]:
        return {"campaign_id": str(r.campaign_id), "type_code": r.type_code, "live": bool(r.live)}

    sessions = evidence["sessions"].get(cid, [])
    encounters = evidence["encounters"].get(cid, [])
    events = evidence["events"].get(cid, [])
    states = evidence["state_timelines"].get(cid, [])
    by_campaign = {
        name: _by_campaign_counts(evidence[name].get(cid, []))
        for name in ("public_profiles", "player_profiles", "revelations", "resource_grants")
    }
    audit: dict[tuple[str | None, str | None], int] = defaultdict(int)
    for a in evidence["audit"].get(cid, []):
        audit[(_s(a.actor_user_id), a.command_name)] += 1

    cited_campaigns = {str(r.campaign_id) for r in relationships + sessions}
    cited_campaigns |= {str(e.campaign_id) for e in encounters + events if e.campaign_id}
    for counts in by_campaign.values():
        cited_campaigns |= set(counts)
    cited_timelines = {str(x.timeline_id) for x in encounters + events + states if x.timeline_id}
    cross_world = any(campaign_worlds.get(c) != world for c in cited_campaigns) or any(
        timeline_worlds.get(t) != world for t in cited_timelines
    )

    live_assignment_campaigns = {str(r.campaign_id) for r in assignments if r.live}
    legacy_candidates = [r for r in legacy if r.type_code in _CONTROLLER_TYPES]
    type_code = row.entity_type_code
    marker_conflict = (
        is_pc == is_npc
        or (type_code == "player_character") != is_pc
        or (type_code == "npc") != is_npc
    )
    usage = bool(relationships or sessions or encounters or events or states) or any(
        by_campaign.values()
    )
    flags = {
        "no_usage_evidence": not usage,
        "marker_conflict": marker_conflict,
        "cross_world_evidence": cross_world,
        "draft_or_archived": row.canon_status == "draft" or row.lifecycle == "archived",
        "legacy_controller_without_assignment": any(
            r.live and str(r.campaign_id) not in live_assignment_campaigns
            for r in legacy_candidates
        ),
    }
    marker = {(True, False): "player_character", (False, True): "npc", (True, True): "both"}.get(
        (is_pc, is_npc), "neither"
    )
    return {
        "character_id": str(cid),
        "world_id": world,
        "canonical_name": row.canonical_name,
        "entity_type_code": type_code,
        "canon_status": row.canon_status,
        "lifecycle": row.lifecycle,
        "markers": {"player_character": is_pc, "npc": is_npc, "class": marker},
        "evidence": {
            "player_user_id": _s(row.player_user_id),
            "legacy_relationships": sorted(
                (rel(r) for r in legacy),
                key=lambda r: (r["campaign_id"], r["type_code"], r["live"]),
            ),
            "adr_2_10_candidates": sorted(
                (rel(r) for r in legacy_candidates),
                key=lambda r: (r["campaign_id"], r["type_code"], r["live"]),
            ),
            "control_assignments": sorted(
                (rel(r) for r in assignments),
                key=lambda r: (r["campaign_id"], r["type_code"], r["live"]),
            ),
            "sessions": sorted(
                (
                    {"campaign_id": str(s.campaign_id), "session_id": str(s.session_id)}
                    for s in sessions
                ),
                key=lambda s: (s["campaign_id"], s["session_id"]),
            ),
            "encounters": sorted(
                (
                    {
                        "encounter_id": str(e.encounter_id),
                        "campaign_id": _s(e.campaign_id),
                        "timeline_id": str(e.timeline_id),
                    }
                    for e in encounters
                ),
                key=lambda e: e["encounter_id"],
            ),
            "events": sorted(
                (
                    {
                        "event_id": str(e.event_id),
                        "campaign_id": _s(e.campaign_id),
                        "timeline_id": str(e.timeline_id),
                    }
                    for e in events
                ),
                key=lambda e: e["event_id"],
            ),
            "state_timelines": sorted(
                (
                    {
                        "timeline_id": str(s.timeline_id),
                        "campaigns": timeline_campaigns.get(str(s.timeline_id), []),
                    }
                    for s in states
                ),
                key=lambda s: s["timeline_id"],
            ),
            "campaign_records": by_campaign,
            "builds": len(evidence["builds"].get(cid, [])),
            "portrayal_versions": len(evidence["portrayal_versions"].get(cid, [])),
            "audit": sorted(
                (
                    {"actor_user_id": actor, "command_name": command, "rows": count}
                    for (actor, command), count in audit.items()
                ),
                key=lambda a: (a["actor_user_id"] or "", a["command_name"] or ""),
            ),
        },
        "prior_access": prior_access,
        "s02_would_write": {"pending_legacy_exception": is_pc},
        "flags": flags,
    }


DRIFT_ATTEMPTS = 3


def build_manifest(connection: Connection) -> dict[str, Any]:
    """The manifest body (canonical once serialized with `canonical_json`). Refuses any transaction
    that is not `READ COMMITTED, READ ONLY` and a database not at the code's head revision.

    Each attempt is returned only when the before/after `pg_current_snapshot()` representations
    match. This catches source-writer XID visibility changes during the multi-statement build, but
    not every transaction begin/end; unrelated XID activity can also cause a conservative retry.
    The body is rebuilt up to `DRIFT_ATTEMPTS` times without waiting, then refused."""
    _require_snapshot(connection)
    for _attempt in range(DRIFT_ATTEMPTS):
        started = _write_horizon(connection)
        body = _build_body(connection)
        if _write_horizon(connection) == started:
            return body
    raise ManifestRefusedError(
        f"the database changed during each of {DRIFT_ATTEMPTS} builds; run it on a quiet restored copy"
    )


def _build_body(connection: Connection) -> dict[str, Any]:
    revision = code_head_revision()
    worlds = connection.execute(
        text("""
            SELECT w.world_id, w.name, ls.code AS lifecycle
            FROM core.worlds w
            JOIN core.lifecycle_statuses ls ON ls.lifecycle_status_id = w.lifecycle_status_id
        """)
    ).all()
    characters = connection.execute(
        text("""
            SELECT ch.character_id, e.world_id, e.canonical_name, et.code AS entity_type_code,
                   cs.code AS canon_status, ls.code AS lifecycle,
                   pc.player_character_id IS NOT NULL AS is_pc, n.npc_id IS NOT NULL AS is_npc,
                   pc.player_user_id
            FROM character.characters ch
            JOIN core.entities e ON e.entity_id = ch.character_id
            JOIN core.entity_types et ON et.entity_type_id = e.entity_type_id
            JOIN core.canon_statuses cs ON cs.canon_status_id = e.canon_status_id
            JOIN core.lifecycle_statuses ls ON ls.lifecycle_status_id = e.lifecycle_status_id
            LEFT JOIN character.player_characters pc ON pc.player_character_id = ch.character_id
            LEFT JOIN character.npcs n ON n.npc_id = ch.character_id
        """)
    ).all()
    campaign_rows = connection.execute(
        text("""
            SELECT c.campaign_id, c.timeline_id, c.ruleset_version_id, t.world_id
            FROM campaign.campaigns c JOIN campaign.timelines t ON t.timeline_id = c.timeline_id
        """)
    ).all()
    campaign_worlds = {str(r.campaign_id): str(r.world_id) for r in campaign_rows}
    timeline_worlds = {
        str(r.timeline_id): str(r.world_id)
        for r in connection.execute(text("SELECT timeline_id, world_id FROM campaign.timelines"))
    }
    timeline_campaigns: dict[str, list[dict[str, str]]] = defaultdict(list)
    for r in sorted(campaign_rows, key=lambda r: str(r.campaign_id)):
        timeline_campaigns[str(r.timeline_id)].append(
            {"campaign_id": str(r.campaign_id), "ruleset_version_id": str(r.ruleset_version_id)}
        )
    evidence = _evidence(connection)

    by_world: dict[uuid.UUID, list[Any]] = defaultdict(list)
    for row in characters:
        by_world[row.world_id].append(row)
    out_worlds = []
    for world in sorted(worlds, key=lambda w: str(w.world_id)):
        principals = _world_principals(connection, world.world_id)
        rules: dict[str, dict[str, Any]] = {}
        entries = []
        for row in sorted(by_world.get(world.world_id, []), key=lambda r: str(r.character_id)):
            if row.entity_type_code not in rules:
                rules[row.entity_type_code] = _prior_access(row.entity_type_code, principals)
            entries.append(
                _character_entry(
                    row,
                    evidence,
                    prior_access=rules[row.entity_type_code],
                    campaign_worlds=campaign_worlds,
                    timeline_worlds=timeline_worlds,
                    timeline_campaigns=timeline_campaigns,
                )
            )
        out_worlds.append(
            {
                "world_id": str(world.world_id),
                "name": world.name,
                "lifecycle": world.lifecycle,
                "campaigns": principals["campaigns"],
                "users": principals["users"],
                "characters": entries,
            }
        )
    all_entries = [c for w in out_worlds for c in w["characters"]]
    flag_counts = {
        flag: sum(1 for c in all_entries if c["flags"][flag])
        for flag in (all_entries[0]["flags"] if all_entries else {})
    }
    return {
        "format": MANIFEST_FORMAT,
        "database_revision": revision,
        "worlds": out_worlds,
        "summary": {
            "worlds": len(out_worlds),
            "characters": len(all_entries),
            "player_characters": sum(1 for c in all_entries if c["markers"]["player_character"]),
            "pending_exceptions_s02_would_write": sum(
                1 for c in all_entries if c["s02_would_write"]["pending_legacy_exception"]
            ),
            "flags": dict(sorted(flag_counts.items())),
        },
    }
