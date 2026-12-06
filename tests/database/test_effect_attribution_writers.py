"""Origin attribution at write and the authoring rule (P15-C16-S02-T01; plan §3.5, §6.3, Amendment K §4.4).

Every command that writes a campaign-mechanical or shared-knowledge effect records one `authorized_at_write`
attribution per such effect, to the route campaign it authorized, with the acting user, in the same transaction;
narrative effects take none. Revision 160's deferred trigger refuses, at commit, any new protected effect without its
attribution, and nothing from that transaction remains.

The API cases run on the per-test rolled-back connection, where a deferred trigger would never fire, so each one ends
with `SET CONSTRAINTS ALL IMMEDIATE`: that runs every deferred check queued so far, exactly as COMMIT would. The W4
cases commit for real, on throwaway rows of the per-session database, and clean up after themselves.

- W1  mechanical paths: hit points, condition apply and remove, build activation, encounter damage through the route,
      item award (mixed), transfer, equip, unequip, damage, repair, consume, attune, end attunement, destroy.
- W1a knowledge paths: party reveal (`knowledge` through the AI proposal path and `knowledge_runtime` through the
      route), character knowledge, knowledge transfer, belief change, make public, item identification, interaction
      discovery.
- W2  narrative paths write none: the clock, a hazard check, an award's ownership effect.
- W3  corrections of an hit-point, build, item and knowledge event attribute their compensating effects to the
      correcting campaign and leave the original attributions untouched.
- W4  at commit: a protected effect without attribution, or on a campaign-less event, or written by an unscoped
      encounter command, is refused and leaves nothing; a valid write commits whole; a rollback leaves nothing.
- W5  an idempotent replay returns the stored receipt and writes no effect and no attribution.
"""

import uuid
from collections.abc import Iterator

import pytest
from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import IntegrityError

from dnd_ai.commands.ai_proposals import _apply_proposal
from dnd_ai.commands.encounters import (
    EncounterCampaignRequiredError,
    resolve_combat_turn,
    start_encounter,
)
from dnd_ai.domain.effect_classes import ATTRIBUTED_CLASSES
from tests.authoring_support import AuthoringHarness, harness_fixture_factory
from tests.content_support import ContentSetup
from tests.database.test_api_character_builds import activate, create_build, initialize
from tests.database.test_api_event_corrections import character_with_hp, published_pc, void
from tests.database.test_api_item_runtime import award, homebrew_definition, item, op, transfer
from tests.database.test_api_knowledge_runtime import learn, post, published_claim, published_npc
from tests.database.test_api_knowledge_runtime import published_place as knowledge_place
from tests.database.test_api_routes_travel import clock_at
from tests.factories import (
    make_area_hazard,
    make_campaign,
    make_campaign_character_state,
    make_campaign_party,
    make_character,
    make_dungeon,
    make_dungeon_area,
    make_event,
    make_event_effect,
    make_knowledge_item,
    make_party,
    make_timeline,
    make_world,
    make_world_time,
)

pytestmark = pytest.mark.database


@pytest.fixture
def harness(db_connection: Connection) -> Iterator[AuthoringHarness]:
    yield from harness_fixture_factory()(db_connection)


@pytest.fixture
def s(harness: AuthoringHarness, db_connection: Connection) -> Iterator[ContentSetup]:
    setup = ContentSetup(harness, db_connection)
    clock_at(setup, 5)
    yield setup
    # The commit-time check, after the test's last request: the R01 statement guard refuses a session-level SET
    # between requests, so it runs once here, over every effect the test wrote.
    _commit_check(db_connection)


# --- the check every writer case ends with -----------------------------------------------------------


def _effects(connection: Connection, event_id: str | uuid.UUID) -> list:
    return list(
        connection.execute(
            text("""
                SELECT ee.target_component, k.code AS effect_class, a.campaign_id, b.code AS basis,
                       a.authorized_by_user_id, a.event_id AS attributed_event_id
                FROM narrative.event_effects ee
                JOIN campaign.effect_component_classes r ON r.target_component = ee.target_component
                JOIN campaign.effect_classes k ON k.effect_class_id = r.effect_class_id
                LEFT JOIN campaign.event_effect_attributions a ON a.event_effect_id = ee.event_effect_id
                LEFT JOIN campaign.effect_attribution_bases b
                    ON b.effect_attribution_basis_id = a.effect_attribution_basis_id
                WHERE ee.event_id = :e
                ORDER BY ee.target_component
            """),
            {"e": event_id},
        ).all()
    )


def _runtime(s: ContentSetup, path: str) -> str:
    return f"/campaigns/{s.cid}/{path}"


def _commit_check(connection: Connection) -> None:
    """Run every deferred check queued in the test's transaction, the authoring rule included, as COMMIT would."""
    connection.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))


def attributed(
    s: ContentSetup, event_id: str | uuid.UUID, *, user: uuid.UUID | None = None
) -> dict[str, bool]:
    """{component: attributed} for the event. Every protected effect carries one authorized_at_write attribution
    to the route campaign and the acting user; every narrative effect carries none. The fixture's teardown then runs
    the commit-time authoring check over everything the test wrote."""
    rows = _effects(s.connection, event_id)
    assert rows, f"event {event_id} has no effects"
    expected_user = s.gm.user_id if user is None else user
    for row in rows:
        if row.effect_class in ATTRIBUTED_CLASSES:
            assert (str(row.campaign_id), row.basis, row.authorized_by_user_id) == (
                s.cid,
                "authorized_at_write",
                expected_user,
            ), row
            assert str(row.attributed_event_id) == str(event_id)
        else:
            assert row.campaign_id is None, row
    return {row.target_component: row.campaign_id is not None for row in rows}


def attribution_count(connection: Connection) -> int:
    return int(
        connection.execute(text("SELECT count(*) FROM campaign.event_effect_attributions")).scalar()
        or 0
    )


def _campaign_lookup(s: ContentSetup, table: str, key: str) -> uuid.UUID:
    value = s.connection.execute(
        text(  # noqa: S608 - fixed table and key names
            f"SELECT x.{key} FROM rules.{table} x JOIN campaign.campaigns c "
            "ON c.ruleset_version_id = x.ruleset_version_id WHERE c.campaign_id = :c "
            "ORDER BY x.code LIMIT 1"
        ),
        {"c": s.cid},
    ).scalar()
    assert isinstance(value, uuid.UUID)
    return value


def _now(s: ContentSetup) -> str:
    return str(
        s.connection.execute(
            text("""
                SELECT tc.current_world_time_id FROM campaign.timeline_clocks tc
                JOIN campaign.campaigns c ON c.timeline_id = tc.timeline_id WHERE c.campaign_id = :c
            """),
            {"c": s.cid},
        ).scalar()
    )


def _hit_points(s: ContentSetup, character: str, delta: int, key: str | None = None):  # type: ignore[no-untyped-def]
    return s.gm.post_raw(
        _runtime(s, f"characters/{character}/hit-points"),
        {"world_time_id": _now(s), "delta": delta},
        key=key or s.gm.fresh_key(),
    )


# --- W1: mechanical -------------------------------------------------------------------------------


def test_w1_hit_points_and_conditions_are_attributed_to_the_route_campaign(s: ContentSetup) -> None:
    character = character_with_hp(s)
    hurt = _hit_points(s, character, -5)
    assert hurt.status_code == 200, hurt.text
    assert attributed(s, hurt.json()["event_id"]) == {"current_hit_points": True}

    condition = _campaign_lookup(s, "conditions", "condition_id")
    applied = s.gm.post_raw(
        _runtime(s, f"characters/{character}/conditions"),
        {"world_time_id": _now(s), "condition_id": str(condition)},
        key=s.gm.fresh_key(),
    )
    assert applied.status_code == 200, applied.text
    assert attributed(s, applied.json()["event_id"]) == {"condition_id": True}
    removed = s.gm.post_raw(
        _runtime(s, f"characters/{character}/conditions/{condition}/remove"),
        {"world_time_id": _now(s)},
        key=s.gm.fresh_key(),
    )
    assert removed.status_code == 200, removed.text
    assert attributed(s, removed.json()["event_id"]) == {"condition_id": True}


def _activation_event(s: ContentSetup) -> str:
    character = published_pc(s, "Brin")
    one = create_build(s, character)["character_build_id"]
    two = create_build(s, character, label="Level 2")["character_build_id"]
    initialize(s, character)
    assert activate(s, character, one, None).status_code == 200  # administrative baseline, no event
    second = activate(s, character, two, one)
    assert second.status_code == 200, second.text
    return str(second.json()["event_id"])


def test_w1_build_activation_is_attributed(s: ContentSetup) -> None:
    assert attributed(s, _activation_event(s)) == {"character_build_id": True}


def test_w1_encounter_damage_through_the_route_is_attributed(s: ContentSetup) -> None:
    defender = character_with_hp(s)
    attacker = published_pc(s, "Rin")
    started = s.gm.post_raw(
        _runtime(s, "encounters"),
        {"world_time_id": _now(s), "participant_entity_ids": [attacker, defender]},
        key=s.gm.fresh_key(),
    )
    assert started.status_code == 201, started.text
    turn = s.gm.post_raw(
        _runtime(s, f"encounters/{started.json()['encounter_id']}/turns"),
        {
            "round_number": 1,
            "turn_order": 0,
            "actor_entity_id": attacker,
            "target_entity_id": defender,
            "hit": True,
            "damage_amount": 4,
        },
        key=s.gm.fresh_key(),
    )
    assert turn.status_code == 201, turn.text
    assert attributed(s, turn.json()["event_id"]) == {"current_hit_points": True}


def test_w1_every_item_operation_attributes_its_mechanical_effects_only(s: ContentSetup) -> None:
    holder, other = published_pc(s, "Aldric"), published_pc(s, "Bryn")
    ring = item(
        s, "Ring", definition=homebrew_definition(s, "Ring of Foo", requires_attunement=True)
    )
    item_id = ring["item_instance_id"]
    awarded = award(s, item_id, holder, None, quantity=2)
    assert awarded.status_code == 200, awarded.text
    # W1 (mixed) and W2: the award's ownership effect is narrative and takes none.
    assert attributed(s, awarded.json()["event_id"]) == {
        "inventory_entries.location": True,
        "item_ownership": False,
        "item_state": True,
    }
    token = awarded.json()["last_event_id"]
    for name, extra, components in (
        ("equip", {}, {"item_state"}),
        ("unequip", {}, {"item_state"}),
        ("damage", {"amount": 30}, {"item_state"}),
        ("repair", {"amount": 10}, {"item_state"}),
        ("attune", {"character_id": holder}, {"item_attuned", "item_state"}),
    ):
        done = op(s, item_id, name, token, **extra)
        assert done.status_code == 200, (name, done.text)
        assert set(attributed(s, done.json()["event_id"])) == components, name
        token = done.json()["last_event_id"]
    clock_at(s, 6)
    ended = op(s, item_id, "end-attunement", token)
    assert ended.status_code == 200, ended.text
    assert set(attributed(s, ended.json()["event_id"])) == {"item_attunement_ended", "item_state"}
    token = ended.json()["last_event_id"]
    moved = transfer(s, item_id, token, holder_entity_id=other, transfer_ownership=True)
    assert moved.status_code == 200, moved.text
    assert attributed(s, moved.json()["event_id"]) == {
        "inventory_entries.location": True,
        "item_ownership": False,
        "item_state": True,
    }
    token = moved.json()["event_id"]  # the transfer route returns its event, which is the new token
    used = op(s, item_id, "consume", token, amount=1)
    assert used.status_code == 200, used.text
    assert set(attributed(s, used.json()["event_id"])) == {"item_state"}
    destroyed = op(s, item_id, "destroy", used.json()["last_event_id"])
    assert destroyed.status_code == 200, destroyed.text
    assert set(attributed(s, destroyed.json()["event_id"])) == {"item_state"}


# --- W1a: knowledge -------------------------------------------------------------------------------


def test_w1a_knowledge_runtime_paths_are_attributed(s: ContentSetup) -> None:
    claim = published_claim(s)
    mira, tom = published_npc(s, "Mira"), published_npc(s, "Tom")
    learned = learn(s, claim, mira, interpretation="The duke is ill.")
    assert learned.status_code == 201, learned.text
    assert attributed(s, learned.json()["event_id"]) == {"knowledge_learned": True}

    sent = post(s, claim, "transfer", {"source_entity_id": mira, "recipient_entity_id": tom})
    assert sent.status_code == 201, sent.text
    assert attributed(s, sent.json()["event_id"]) == {"knowledge_learned": True}

    knower = s.connection.execute(
        text(
            "SELECT entity_knowledge_id FROM knowledge.entity_knowledge "
            "WHERE knowledge_item_id = :k AND knower_entity_id = :n"
        ),
        {"k": claim, "n": mira},
    ).scalar()
    changed = s.gm.post_raw(
        f"/campaigns/{s.cid}/knowledge/knowers/{knower}/belief",
        {
            "expected_last_event_id": learned.json()["event_id"],
            "awareness_level": "rumored",
            "confidence": 40,
        },
        key=s.gm.fresh_key(),
    )
    assert changed.status_code == 200, changed.text
    assert attributed(s, changed.json()["event_id"]) == {
        "belief_awareness_level": True,
        "belief_confidence": True,
    }

    made = post(s, claim, "make-public", {"location_id": knowledge_place(s)})
    assert made.status_code == 201, made.text
    assert attributed(s, made.json()["event_id"]) == {"knowledge_public": True}

    party = make_party(s.connection, s.world_id, "Red")
    make_campaign_party(s.connection, uuid.UUID(s.cid), party)
    told = post(s, claim, "reveal-to-party", {"party_id": str(party)})
    assert told.status_code == 201, told.text
    assert attributed(s, told.json()["event_id"]) == {
        "awareness_level": True,
        "party_discovered": True,
    }


def test_w1a_an_approved_ai_reveal_is_attributed_to_its_campaign_and_reviewer(
    s: ContentSetup,
) -> None:
    """The indirect path through `knowledge.reveal_knowledge_to_party` (not in the plan's §2.1 table)."""
    claim = published_claim(s, "The well is poisoned.")
    party = make_party(s.connection, s.world_id, "Blue")
    make_campaign_party(s.connection, uuid.UUID(s.cid), party)
    timeline = s.connection.execute(
        text("SELECT timeline_id FROM campaign.campaigns WHERE campaign_id = :c"), {"c": s.cid}
    ).scalar()
    event_id = _apply_proposal(
        s.connection,
        ai_proposed_change_id=uuid.uuid4(),
        proposal_kind="reveal_knowledge",
        proposed_arguments={
            "knowledge_item_id": claim,
            "party_id": str(party),
            "timeline_id": str(timeline),
            "world_time_id": _now(s),
        },
        campaign_id=uuid.UUID(s.cid),
        actor_user_id=s.player.user_id,
    )
    assert attributed(s, event_id, user=s.player.user_id) == {
        "awareness_level": True,
        "party_discovered": True,
    }


def test_w1a_item_identification_is_attributed(s: ContentSetup) -> None:
    knower = published_pc(s, "Aldric")
    item_id = item(s)["item_instance_id"]
    identified = s.gm.post_raw(
        _runtime(s, f"items/{item_id}/identify"),
        {"world_time_id": _now(s), "knower_entity_id": knower, "new_level": "fully_identified"},
        key=s.gm.fresh_key(),
    )
    assert identified.status_code == 200, identified.text
    assert attributed(s, identified.json()["event_id"]) == {"identification_level": True}


def _search(s: ContentSetup, actor: str, hazard: uuid.UUID) -> str:
    performed = s.gm.post_raw(
        _runtime(s, "interactions"),
        {
            "world_time_id": _now(s),
            "actor_entity_id": actor,
            "interaction_type_code": "search",
            "targets": [{"target_area_hazard_id": str(hazard)}],
            "check_requests": [
                {
                    "check_kind": "skill_check",
                    "difficulty": 10,
                    "skill_id": str(_campaign_lookup(s, "skills", "skill_id")),
                    "target_index": 0,
                }
            ],
        },
        key=s.gm.fresh_key(),
    )
    assert performed.status_code == 201, performed.text
    return str(performed.json()["check_request_ids"][0])


def test_w1a_a_discovery_is_attributed_and_its_hazard_event_is_not(s: ContentSetup) -> None:
    actor = published_pc(s, "Rin")
    area = make_dungeon_area(s.connection, make_dungeon(s.connection, s.world_id))
    hazard = make_area_hazard(s.connection, area, is_hidden=True)
    make_knowledge_item(s.connection, s.world_id, subject_area_hazard_id=hazard)
    party = make_party(s.connection, s.world_id, "Green")
    check = _search(s, actor, hazard)
    resolved = s.gm.post_raw(
        _runtime(s, f"checks/{check}/resolve"),
        {"degree_of_success": "success", "roll": 18, "total": 20, "party_id": str(party)},
        key=s.gm.fresh_key(),
    )
    assert resolved.status_code == 201, resolved.text
    body = resolved.json()
    assert attributed(s, body["discovery_event_id"]) == {"discovered": True}
    # W2: the search's own hazard reaction, when it records one, is narrative.
    if body["event_id"] is not None:
        assert not any(attributed(s, body["event_id"]).values())


# --- W2: narrative ----------------------------------------------------------------------------------


def test_w2_narrative_commands_write_no_attribution(s: ContentSetup) -> None:
    before = attribution_count(s.connection)
    clock_at(s, 7)
    clock_event = s.connection.execute(
        text("""
            SELECT tc.last_event_id FROM campaign.timeline_clocks tc
            JOIN campaign.campaigns c ON c.timeline_id = tc.timeline_id WHERE c.campaign_id = :c
        """),
        {"c": s.cid},
    ).scalar()
    assert attributed(s, clock_event) == {"current_world_time_id": False}
    assert attribution_count(s.connection) == before


# --- W3: corrections --------------------------------------------------------------------------------


def _correcting_event(s: ContentSetup, event_id: str) -> str:
    voided = void(s, event_id)
    assert voided.status_code == 200, voided.text
    return str(voided.json()["correcting_event_id"])


def _original_attributions(s: ContentSetup, event_id: str) -> list:
    return list(
        s.connection.execute(
            text(
                "SELECT event_effect_attribution_id, campaign_id, recorded_at "
                "FROM campaign.event_effect_attributions WHERE event_id = :e ORDER BY 1"
            ),
            {"e": event_id},
        ).all()
    )


def test_w3_corrections_attribute_their_compensating_effects_to_the_correcting_campaign(
    s: ContentSetup,
) -> None:
    character = character_with_hp(s)
    hurt = _hit_points(s, character, -3).json()["event_id"]
    activation = _activation_event(s)
    holder = published_pc(s, "Aldric")
    awarded = award(s, item(s)["item_instance_id"], holder).json()["event_id"]
    claim = published_claim(s)
    party = make_party(s.connection, s.world_id, "Red")
    make_campaign_party(s.connection, uuid.UUID(s.cid), party)
    revealed = post(s, claim, "reveal-to-party", {"party_id": str(party)}).json()["event_id"]

    for original, expected in (
        (hurt, {"current_hit_points": True}),
        (activation, {"character_build_id": True}),
        (
            awarded,
            {"inventory_entries.location": True, "item_ownership": False, "item_state": True},
        ),
        (revealed, {"awareness_level": True, "party_discovered": True}),
    ):
        kept = _original_attributions(s, original)
        assert attributed(s, _correcting_event(s, original)) == expected
        assert _original_attributions(s, original) == kept  # A4: never moved or rewritten


# --- W5: replay -------------------------------------------------------------------------------------


def test_w5_a_replayed_request_writes_no_effect_and_no_attribution(s: ContentSetup) -> None:
    character = character_with_hp(s)
    key = s.gm.fresh_key()
    first = _hit_points(s, character, -2, key=key)
    assert first.status_code == 200, first.text
    effects = int(
        s.connection.execute(text("SELECT count(*) FROM narrative.event_effects")).scalar() or 0
    )
    attributions = attribution_count(s.connection)
    replay = _hit_points(s, character, -2, key=key)
    assert replay.status_code == 200 and replay.json() == first.json()
    assert (
        int(
            s.connection.execute(text("SELECT count(*) FROM narrative.event_effects")).scalar() or 0
        )
        == effects
    )
    assert attribution_count(s.connection) == attributions


# --- W4: the authoring rule at commit -----------------------------------------------------------------


class World:
    def __init__(self, connection: Connection) -> None:
        self.world_id = make_world(connection, slug=f"authoring-rule-{uuid.uuid4().hex[:8]}")
        self.timeline_id = make_timeline(connection, self.world_id, is_primary=True)
        self.time_id = make_world_time(connection, self.world_id, 10)
        self.campaign_id = make_campaign(
            connection, self.timeline_id, lifecycle_status_code="pending"
        )
        self.subject = make_character(connection, self.world_id, name="Subject")


@pytest.fixture
def w(postgres_engine: Engine) -> Iterator[World]:
    with postgres_engine.begin() as connection:
        world = World(connection)
    yield world
    with postgres_engine.begin() as cleanup:
        cleanup.execute(text("SET LOCAL session_replication_role = replica"))
        cleanup.execute(
            text("DELETE FROM campaign.event_effect_attributions WHERE campaign_id = :c"),
            {"c": world.campaign_id},
        )
        cleanup.execute(
            text("DELETE FROM campaign.character_state WHERE timeline_id = :t"),
            {"t": world.timeline_id},
        )
        cleanup.execute(  # P15-C17: campaign-keyed state, written by the switched commands
            text("DELETE FROM campaign.campaign_character_state WHERE timeline_id = :t"),
            {"t": world.timeline_id},
        )
        cleanup.execute(
            text("DELETE FROM interaction.interactions WHERE timeline_id = :t"),
            {"t": world.timeline_id},
        )
        cleanup.execute(
            text("DELETE FROM campaign.campaigns WHERE campaign_id = :c"), {"c": world.campaign_id}
        )
        cleanup.execute(
            text("DELETE FROM core.entities WHERE world_id = :w"), {"w": world.world_id}
        )
        cleanup.execute(text("DELETE FROM core.worlds WHERE world_id = :w"), {"w": world.world_id})


def _exists(engine: Engine, table: str, key: str, value: uuid.UUID) -> bool:
    with engine.connect() as verify:
        return bool(
            verify.execute(
                text(f"SELECT EXISTS (SELECT 1 FROM {table} WHERE {key} = :v)"),  # noqa: S608
                {"v": value},
            ).scalar()
        )


@pytest.mark.parametrize("code", ["current_hit_points", "awareness_level"])
def test_w4_a_protected_effect_without_attribution_is_refused_at_commit_and_leaves_nothing(
    postgres_engine: Engine, w: World, code: str
) -> None:
    ids: dict[str, uuid.UUID] = {}
    with (
        pytest.raises(IntegrityError, match="has no origin attribution"),
        postgres_engine.begin() as connection,
    ):
        ids["event"] = make_event(
            connection, w.world_id, w.timeline_id, w.time_id, campaign_id=w.campaign_id
        )
        ids["effect"] = make_event_effect(
            connection, ids["event"], target_entity_id=w.subject, target_component=code
        )
    assert not _exists(postgres_engine, "narrative.events", "event_id", ids["event"])
    assert not _exists(postgres_engine, "narrative.event_effects", "event_effect_id", ids["effect"])


def test_w4_a_protected_effect_on_a_campaign_less_event_is_refused_at_commit(
    postgres_engine: Engine, w: World
) -> None:
    ids: dict[str, uuid.UUID] = {}
    with (
        pytest.raises(IntegrityError, match="campaign-less event"),
        postgres_engine.begin() as connection,
    ):
        ids["event"] = make_event(connection, w.world_id, w.timeline_id, w.time_id)
        make_event_effect(
            connection,
            ids["event"],
            target_entity_id=w.subject,
            target_component="condition_id",
        )
    assert not _exists(postgres_engine, "narrative.events", "event_id", ids["event"])


def test_w4_an_unscoped_encounter_turn_cannot_commit_damage_and_leaves_nothing(
    postgres_engine: Engine, w: World
) -> None:
    """The unscoped encounter mode has no route campaign: its damage is never attributed from the event's
    campaign read back, so it is refused, for a campaign-less and for a campaign-owned encounter alike.
    P15-C17-S01-T02 adaptation (plan §3.5, §3.9 item 5): the refusal is now the explicit 409
    `encounter_campaign_required`, before any write, instead of A5's or E1's refusal at COMMIT; "leaves nothing" is
    unchanged and the HP read is the campaign row."""
    with postgres_engine.begin() as connection:
        attacker = make_character(connection, w.world_id, name="Rin")
        make_campaign_character_state(
            connection, w.campaign_id, w.subject, current_hit_points=20, maximum_hit_points=20
        )
    for campaign_id in (None, w.campaign_id):
        start = start_encounter(
            postgres_engine,
            timeline_id=w.timeline_id,
            world_time_id=w.time_id,
            participant_entity_ids=(attacker, w.subject),
            campaign_id=campaign_id,
        )
        with pytest.raises(EncounterCampaignRequiredError):
            resolve_combat_turn(
                postgres_engine,
                encounter_id=start.encounter_id,
                round_number=1,
                turn_order=0,
                actor_entity_id=attacker,
                world_time_id=w.time_id,
                target_entity_id=w.subject,
                hit=True,
                damage_amount=6,
            )
        with postgres_engine.connect() as verify:
            assert (
                verify.execute(
                    text(
                        "SELECT current_hit_points FROM campaign.campaign_character_state "
                        "WHERE campaign_id = :campaign AND character_id = :c"
                    ),
                    {"campaign": w.campaign_id, "c": w.subject},
                ).scalar()
                == 20
            )
            assert not verify.execute(
                text(
                    "SELECT EXISTS (SELECT 1 FROM narrative.encounter_turns et "
                    "JOIN narrative.encounter_rounds r ON r.encounter_round_id = et.encounter_round_id "
                    "WHERE r.encounter_id = :e)"
                ),
                {"e": start.encounter_id},
            ).scalar()


def test_w4_a_valid_write_commits_whole_and_a_rollback_leaves_nothing(
    postgres_engine: Engine, w: World
) -> None:
    with postgres_engine.begin() as connection:
        event = make_event(
            connection, w.world_id, w.timeline_id, w.time_id, campaign_id=w.campaign_id
        )
        mechanical = make_event_effect(
            connection,
            event,
            target_entity_id=w.subject,
            target_component="current_hit_points",
            attribute_to_campaign_id=w.campaign_id,
        )
        narrative = make_event_effect(
            connection, event, target_entity_id=w.subject, target_component="current_location_id"
        )
    with postgres_engine.connect() as verify:
        rows = {
            r.event_effect_id: r.campaign_id
            for r in verify.execute(
                text("""
                    SELECT ee.event_effect_id, a.campaign_id FROM narrative.event_effects ee
                    LEFT JOIN campaign.event_effect_attributions a ON a.event_effect_id = ee.event_effect_id
                    WHERE ee.event_id = :e
                """),
                {"e": event},
            )
        }
    assert rows == {mechanical: w.campaign_id, narrative: None}

    ids: dict[str, uuid.UUID] = {}
    with postgres_engine.connect() as connection:
        transaction = connection.begin()
        ids["event"] = make_event(
            connection, w.world_id, w.timeline_id, w.time_id, campaign_id=w.campaign_id
        )
        ids["effect"] = make_event_effect(
            connection,
            ids["event"],
            target_entity_id=w.subject,
            target_component="current_hit_points",
            attribute_to_campaign_id=w.campaign_id,
        )
        transaction.rollback()
    assert not _exists(postgres_engine, "narrative.event_effects", "event_effect_id", ids["effect"])
    assert not _exists(
        postgres_engine, "campaign.event_effect_attributions", "event_effect_id", ids["effect"]
    )
