"""Committed fixture for the P15-C13-S01-T02 manifest tests (plan §5.3).

The T26 shape (B4): world W hosts campaigns A, B and C (active) and D (archived); campaign E is on
another world. Player character P is used by A and B (evidence), Q is an unused player character
and N an NPC (both drafts, the B3 parity targets), and X carries no marker (a marker conflict). The
users cover the B3 matrix: the world owner (campaign owner everywhere on W), a GM without a world
role (A and D), a GM with the world Editor role (B), a GM with the world Reviewer role (C), a GM
whose membership in B has ended, the GM of E, and a player in A.

Synthetic data only. It is committed because the manifest reads its own snapshot on another
connection; each test module builds its own scene with unique names.
"""

import uuid
from dataclasses import dataclass

from sqlalchemy import Connection, Engine, text

from tests.builders import make_authored_campaign, make_authored_world
from tests.factories import (
    make_campaign_membership,
    make_character,
    make_character_build,
    make_character_state,
    make_control_assignment,
    make_encounter,
    make_encounter_participant,
    make_event,
    make_membership_role,
    make_session,
    make_user,
    make_world_role_assignment,
    make_world_time,
)
from tests.player_profile_support import seed_player_profile_in


@dataclass(frozen=True)
class Scene:
    world_id: uuid.UUID
    other_world_id: uuid.UUID
    timeline_id: uuid.UUID
    a: uuid.UUID
    b: uuid.UUID
    c: uuid.UUID
    d: uuid.UUID  # archived
    e: uuid.UUID  # other world
    p: uuid.UUID  # PC used by A and B
    q: uuid.UUID  # unused PC (draft)
    n: uuid.UUID  # NPC (draft)
    x: uuid.UUID  # no marker
    owner: uuid.UUID
    gm_plain: uuid.UUID
    gm_editor: uuid.UUID
    gm_reviewer: uuid.UUID
    gm_ended: uuid.UUID
    gm_other: uuid.UUID
    player: uuid.UUID
    player_user: uuid.UUID  # P's player_user_id (evidence only)
    session_id: uuid.UUID
    encounter_id: uuid.UUID
    event_id: uuid.UUID

    @property
    def users(self) -> dict[str, uuid.UUID]:
        return {
            "owner": self.owner,
            "gm_plain": self.gm_plain,
            "gm_editor": self.gm_editor,
            "gm_reviewer": self.gm_reviewer,
            "gm_ended": self.gm_ended,
            "gm_other": self.gm_other,
            "player": self.player,
        }

    @property
    def campaigns(self) -> dict[str, uuid.UUID]:
        return {"A": self.a, "B": self.b, "C": self.c, "D": self.d, "E": self.e}


def _role(c: Connection, code: str) -> uuid.UUID:
    value = c.execute(
        text("SELECT role_id FROM security.roles WHERE code = :c AND campaign_id IS NULL"),
        {"c": code},
    ).scalar_one()
    assert isinstance(value, uuid.UUID)
    return value


def _member(c: Connection, campaign: uuid.UUID, user: uuid.UUID, role: str) -> uuid.UUID:
    membership = make_campaign_membership(c, campaign, user)
    make_membership_role(c, membership, _role(c, role))
    return membership


def _character(c: Connection, world: uuid.UUID, name: str, kind: str, *, draft: bool) -> uuid.UUID:
    character = make_character(c, world, name=name, entity_type_code=kind)
    if kind == "player_character":
        c.execute(
            text("INSERT INTO character.player_characters (player_character_id) VALUES (:c)"),
            {"c": character},
        )
    elif kind == "npc":
        c.execute(text("INSERT INTO character.npcs (npc_id) VALUES (:c)"), {"c": character})
    if draft:
        c.execute(
            text("""
                UPDATE core.entities SET canon_status_id =
                    (SELECT canon_status_id FROM core.canon_statuses WHERE code = 'draft')
                WHERE entity_id = :c
            """),
            {"c": character},
        )
    return character


def quiesce(engine: Engine) -> None:
    """Run ANALYZE as post-seed maintenance in this throwaway database, matching the restored-copy
    procedure. Earlier drift refusals were suspected to involve background analyze, but that cause
    was not established; the manifest's snapshot comparison can also react to unrelated XID activity."""
    with engine.connect() as connection:
        connection.execute(text("ANALYZE"))
        connection.commit()


def seed_scene(engine: Engine, label: str) -> Scene:
    tag = f"{label}-{uuid.uuid4().hex[:8]}"
    with engine.begin() as c:
        owner = make_user(c, f"Owner {tag}")
        world = make_authored_world(c, owner_user_id=owner, name=f"World W {tag}")
        other_owner = make_user(c, f"Other owner {tag}")
        other = make_authored_world(c, owner_user_id=other_owner, name=f"World E {tag}")
        campaigns = {
            name: make_authored_campaign(c, world, name=f"{name} {tag}") for name in "ABCD"
        }
        e = make_authored_campaign(c, other, name=f"E {tag}")
        users = {
            name: make_user(c, f"{name} {tag}")
            for name in ("gm_plain", "gm_editor", "gm_reviewer", "gm_ended", "gm_other", "player")
        }
        _member(c, campaigns["A"], users["gm_plain"], "gm")
        _member(c, campaigns["D"], users["gm_plain"], "gm")
        _member(c, campaigns["B"], users["gm_editor"], "gm")
        make_world_role_assignment(c, world.world_id, users["gm_editor"], "world_editor")
        _member(c, campaigns["C"], users["gm_reviewer"], "gm")
        make_world_role_assignment(c, world.world_id, users["gm_reviewer"], "world_reviewer")
        ended = _member(c, campaigns["B"], users["gm_ended"], "gm")
        _member(c, e, users["gm_other"], "gm")
        player_membership = _member(c, campaigns["A"], users["player"], "player")

        p = _character(c, world.world_id, f"P {tag}", "player_character", draft=False)
        q = _character(c, world.world_id, f"Q {tag}", "player_character", draft=True)
        n = _character(c, world.world_id, f"N {tag}", "npc", draft=True)
        x = _character(c, world.world_id, f"X {tag}", "character", draft=False)
        player_user = make_user(c, f"P's player {tag}")
        c.execute(
            text(
                "UPDATE character.player_characters SET player_user_id = :u WHERE player_character_id = :p"
            ),
            {"u": player_user, "p": p},
        )

        # B2 evidence for P (A and B use it) and N.
        legacy_member = _member(c, campaigns["A"], make_user(c, f"Legacy {tag}"), "player")
        make_control_assignment(
            c, legacy_member, p, "primary_controller", None, is_assignment=False
        )
        make_control_assignment(c, player_membership, p, "co_controller", "ongoing")
        session = make_session(c, campaigns["A"], 1)
        c.execute(
            text(
                "INSERT INTO campaign.session_participants (session_id, character_id, participation_role) "
                "VALUES (:s, :c, 'player_character')"
            ),
            {"s": session, "c": p},
        )
        time = make_world_time(c, world.world_id, 10)
        encounter = make_encounter(c, world.primary_timeline_id, time, campaign_id=campaigns["B"])
        make_encounter_participant(c, encounter, p)
        event = make_event(
            c, world.world_id, world.primary_timeline_id, time, campaign_id=campaigns["B"]
        )
        c.execute(
            text("""
                INSERT INTO narrative.event_participants (event_id, participant_entity_id, participant_role_id)
                VALUES (:e, :c, (SELECT event_participant_role_id FROM narrative.event_participant_roles
                                 ORDER BY sort_order LIMIT 1))
            """),
            {"e": event, "c": p},
        )
        build = make_character_build(c, p, world.ruleset_version_id, label=f"P build {tag}")
        make_character_state(c, world.primary_timeline_id, p, character_build_id=build)
        seed_player_profile_in(
            c,
            campaign_id=campaigns["A"],
            character_id=p,
            editor_membership_id=player_membership,
            fields={"personality": "Synthetic"},
        )
        c.execute(
            text("""
                INSERT INTO security.resource_grants
                    (campaign_id, grantee_campaign_membership_id, capability_id, character_id,
                     effect, grant_source)
                VALUES (:a, :m, (SELECT capability_id FROM security.capabilities
                                 WHERE code = 'character.view_summary'), :c, 'allow', 'test')
            """),
            {"a": campaigns["A"], "m": player_membership, "c": p},
        )
        for version in (1, 2):
            c.execute(
                text(
                    "INSERT INTO character.npc_portrayal_profiles (npc_id, version_number, voice) "
                    "VALUES (:n, :v, 'synthetic')"
                ),
                {"n": n, "v": version},
            )
        c.execute(
            text("""
                INSERT INTO audit.change_log
                    (change_action_id, schema_name, table_name, record_id, entity_id, world_id,
                     actor_user_id, command_name)
                VALUES ((SELECT change_action_id FROM audit.change_actions WHERE code = 'updated'),
                        'character', 'characters', :p, :p, :w, :u, 'update_character_identity')
            """),
            {"p": p, "w": world.world_id, "u": owner},
        )

        # D is archived and the B membership of gm_ended has ended (after the fixture used them).
        c.execute(
            text("""
                UPDATE campaign.campaigns SET lifecycle_status_id =
                    (SELECT lifecycle_status_id FROM core.lifecycle_statuses WHERE code = 'archived')
                WHERE campaign_id = :d
            """),
            {"d": campaigns["D"]},
        )
        c.execute(
            text("""
                UPDATE security.campaign_memberships SET ended_at = now() + interval '1 second'
                WHERE campaign_membership_id = :m
            """),
            {"m": ended},
        )
    quiesce(engine)
    return Scene(
        world_id=world.world_id,
        other_world_id=other.world_id,
        timeline_id=world.primary_timeline_id,
        a=campaigns["A"],
        b=campaigns["B"],
        c=campaigns["C"],
        d=campaigns["D"],
        e=e,
        p=p,
        q=q,
        n=n,
        x=x,
        owner=owner,
        player_user=player_user,
        session_id=session,
        encounter_id=encounter,
        event_id=event,
        **users,
    )
