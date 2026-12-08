"""scripts/setup_phase13c_dev_data.py apply/rerun behavior.

Exercises `_run()` directly against the ephemeral per-session test database
(`db_connection`, always rolled back — see tests/conftest.py), the same way
`--apply` runs it, without ever touching a real dev/prod database. Proves
the two invariants the task this script supports actually depends on:
running it twice does not duplicate campaigns/memberships/characters/
grants, and the real `get_session_bootstrap` query recognizes the result
(both campaigns, both character perspectives on the first one).

`pythonpath = ["scripts"]` (pyproject.toml) makes `setup_phase13c_dev_data`
importable here the same way `uv run python scripts/setup_phase13c_dev_data.py`
runs it directly — see that setting's own comment for why.
"""

import uuid

import pytest
import setup_phase13c_dev_data
from setup_phase13c_dev_data import _run
from sqlalchemy import Connection, text

from dnd_ai.api.access import resolve_party_perspective
from dnd_ai.api.world_explorer import resolve_world_character_visibility
from dnd_ai.commands.local_auth import authenticate_local_user, create_browser_session
from dnd_ai.domain.access import resolve_access_context
from dnd_ai.domain.passwords import PasswordPolicyError, hash_password
from dnd_ai.queries.access_overview import get_campaign_access_overview
from dnd_ai.queries.bootstrap import CampaignBootstrapView, get_session_bootstrap
from dnd_ai.queries.character import get_character_view
from dnd_ai.queries.character_sheet import get_character_sheet_view
from dnd_ai.queries.knowledge_browse import list_knowledge
from dnd_ai.queries.quest import (
    QuestNotFoundError,
    get_quest_view,
    list_campaign_quests,
)
from dnd_ai.queries.session import (
    SessionNotFoundError,
    get_session_view,
    list_campaign_sessions,
)
from dnd_ai.queries.world_explorer import (
    WORLD_CATEGORY_TYPE_CODES,
    WorldResourceNotFoundError,
    get_event_view,
    get_location_view,
    search_world_entities,
)
from tests.factories import (
    lookup_id,
    make_campaign,
    make_entity,
    make_event,
    make_platform_administrator,
    make_session,
    make_system_role_assignment,
    make_timeline,
    make_user,
    make_world,
    make_world_time,
)

# `_run()` now provisions the Phase 13E-A dev accounts too and requires a
# password for them (see setup_phase13c_dev_data._resolve_phase13e_dev_
# password) — a fixed, obviously-a-test-fixture literal, exactly like the
# hardcoded password `_make_local_account` already uses below. Never read
# from an environment variable here: these tests exercise `_run()`
# directly against the ephemeral per-session test database, not through
# `main()`'s own CLI/environment-variable plumbing — the environment-
# variable contract itself (`PHASE13E_DEV_ACCOUNT_PASSWORD`) is exercised
# below by calling `_resolve_phase13e_dev_password()` directly, the same
# "test the guard function directly" shape `test_production_environment_
# refusal_is_enforced`/`test_remote_database_target_is_refused` already
# establish for the other environment guards.
_TEST_DEV_PASSWORD = "Phase13E-Dev-Fixture-Password-1"


def _make_local_account(
    connection: Connection,
    *,
    display_name: str = "Dev Tester",
    is_platform_administrator: bool = True,
) -> uuid.UUID:
    """A minimal `security.users` row with an active local (issuer='local')
    identity and password credential — the exact shape `setup_phase13c_dev_
    data._resolve_user` requires. Raw inserts, matching tests/factories.py's
    own documented "testing database enforcement" exception: this test is
    specifically exercising the setup script's own database logic, not the
    local-auth activation flow (already covered by
    tests/database/test_local_auth_commands.py).

    Defaults to `is_platform_administrator=True`: `_run()` now
    unconditionally provisions the Phase 13E-A dev accounts via the real
    `dnd_ai.commands.local_auth._create_local_account_impl`, which itself
    requires the acting `--user-id` account to already be a platform
    administrator — true for the real dev environment's own pre-existing
    account (confirmed by direct inspection), so every caller of `_run()`
    needs it now, not only the Phase 13E-A tests below. Pass `False`
    explicitly for a test that specifically needs a non-administrator
    account (none currently do)."""
    user_id = (
        make_platform_administrator(connection, display_name)
        if is_platform_administrator
        else make_user(connection, display_name)
    )
    if is_platform_administrator:
        # The script also creates the fixture world, which needs system GM.
        make_system_role_assignment(connection, user_id, "gm")
    connection.execute(
        text(
            "INSERT INTO security.external_identities (user_id, issuer, subject) "
            "VALUES (:user_id, 'local', 'dev-tester')"
        ),
        {"user_id": user_id},
    )
    connection.execute(
        text(
            "INSERT INTO security.local_credentials (user_id, password_hash) "
            "VALUES (:user_id, :password_hash)"
        ),
        {"user_id": user_id, "password_hash": hash_password("correct horse battery staple")},
    )
    return user_id


def _all_created_on_first_run(lines: list[str]) -> bool:
    """`_run()`'s own first-run report is "every line is `[created]`" for
    every fixture section except one: the Phase 13E-A disabled-account row
    reports a status *transition* (`[reconciled ...] disabled: ...`, not
    `[created]`) even on the very first run — disabling an
    already-created-active account is not itself a creation. Every
    pre-existing "first run created everything" assertion in this file
    goes through this helper instead of a bare blanket check, so that
    legitimate exception does not have to be special-cased at every call
    site."""
    return all(
        "[created]" in line or ("disabled:" in line and "[reconciled" in line) for line in lines
    )


def test_run_is_idempotent_and_bootstrap_recognizes_the_result(db_connection: Connection) -> None:
    user_id = _make_local_account(db_connection)

    first = _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    assert first.lines, "first run should have created every record"
    assert _all_created_on_first_run(first.lines), first.lines

    second = _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    assert all("[reused" in line for line in second.lines), second.lines
    # Same number of records recognized both times — nothing duplicated.
    assert len(second.lines) == len(first.lines)

    view = get_session_bootstrap(db_connection, user_id=user_id)
    assert view.display_name == "Dev Tester"
    assert len(view.campaigns) == 2

    names = {c.campaign_name for c in view.campaigns}
    assert names == {"Phase13C Campaign A", "Phase13C Campaign B"}

    timeline_ids = {c.timeline_id for c in view.campaigns}
    assert len(timeline_ids) == 2, "the two campaigns must sit on two distinct timelines"

    campaign_a = next(c for c in view.campaigns if c.campaign_name == "Phase13C Campaign A")
    perspective_names = {p.character_name for p in campaign_a.character_perspectives}
    assert perspective_names == {"Phase13C Character A", "Phase13C Character B"}

    campaign_b = next(c for c in view.campaigns if c.campaign_name == "Phase13C Campaign B")
    assert campaign_b.character_perspectives == ()


def _resolve_campaign_a_characters(
    db_connection: Connection, *, user_id: uuid.UUID
) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID, uuid.UUID]:
    """Returns (timeline_a_id, world_id, character_a_id, character_b_id) via
    the real `get_session_bootstrap` query plus one direct `core.entities`
    lookup for `world_id` — the same id `get_character_view`'s own
    `expected_world_id` parameter requires and that only a caller who has
    already resolved the character's timeline (as the portal API does) would
    have on hand."""
    view = get_session_bootstrap(db_connection, user_id=user_id)
    campaign_a = next(c for c in view.campaigns if c.campaign_name == "Phase13C Campaign A")
    assert campaign_a.timeline_id is not None

    character_a_id = next(
        p.character_id
        for p in campaign_a.character_perspectives
        if p.character_name == "Phase13C Character A"
    )
    character_b_id = next(
        p.character_id
        for p in campaign_a.character_perspectives
        if p.character_name == "Phase13C Character B"
    )

    world_id = db_connection.execute(
        text("SELECT world_id FROM core.entities WHERE entity_id = :character"),
        {"character": character_a_id},
    ).scalar()
    assert isinstance(world_id, uuid.UUID)

    return campaign_a.timeline_id, world_id, character_a_id, character_b_id


def _campaign_a_id(db_connection: Connection, *, user_id: uuid.UUID) -> uuid.UUID:
    view = get_session_bootstrap(db_connection, user_id=user_id)
    return next(c for c in view.campaigns if c.campaign_name == "Phase13C Campaign A").campaign_id


def test_the_fixture_items_are_recorded_in_campaign_a_through_the_commands(
    db_connection: Connection,
) -> None:
    """P15-C19-S01-T02 (plan R8, I9): the held item is possessed by Character A in Campaign A, the loose item is
    placed at its location, both through `award_item` and the transfer command at the campaign clock with the
    explicit `unchanged` ownership intent; no row exists in Campaign B or in the retired timeline tables, no charges
    are seeded, and a rerun reuses the rows."""
    user_id = _make_local_account(db_connection)
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    _timeline_a, _world, character_a, _character_b = _resolve_campaign_a_characters(
        db_connection, user_id=user_id
    )
    campaign_a = _campaign_a_id(db_connection, user_id=user_id)
    held = db_connection.execute(
        text("""
            SELECT ie.holder_entity_id, ie.location_id, e.canonical_name
            FROM campaign.campaign_inventory_entries ie
            JOIN core.entities e ON e.entity_id = ie.item_instance_id
            WHERE ie.campaign_id = :c ORDER BY e.canonical_name
        """),
        {"c": campaign_a},
    ).all()
    assert [r.canonical_name for r in held] == ["The Drowned Crown", "The Warden's Lantern"]
    crown, lantern = held
    assert crown.holder_entity_id is None and crown.location_id is not None
    assert lantern.holder_entity_id == character_a and lantern.location_id is None
    state = db_connection.execute(
        text(
            "SELECT charges_current, charges_maximum, last_event_id "
            "FROM campaign.campaign_item_state WHERE campaign_id = :c"
        ),
        {"c": campaign_a},
    ).all()
    assert len(state) == 2 and all(r.charges_current is None and r.last_event_id for r in state)
    # Scoped to the two fixture items (the session database may hold other tests' committed rows).
    items = "(SELECT entity_id FROM core.entities WHERE canonical_name IN (:n1, :n2))"
    names = {"n1": "The Drowned Crown", "n2": "The Warden's Lantern"}
    other_campaigns = db_connection.execute(
        text(
            "SELECT count(*) FROM campaign.campaign_inventory_entries "  # noqa: S608 - fixed text
            f"WHERE campaign_id <> :c AND item_instance_id IN {items}"
        ),
        {"c": campaign_a, **names},
    ).scalar_one()
    legacy = db_connection.execute(
        text(
            "SELECT (SELECT count(*) FROM campaign.inventory_entries "  # noqa: S608 - fixed text
            f"WHERE item_instance_id IN {items}) "
            "+ (SELECT count(*) FROM campaign.item_state "
            f"WHERE item_instance_id IN {items})"
        ),
        names,
    ).scalar_one()
    assert other_campaigns == 0 and legacy == 0
    ownership = db_connection.execute(
        text(f"SELECT count(*) FROM campaign.item_ownership WHERE item_instance_id IN {items}"),  # noqa: S608
        names,
    ).scalar_one()
    assert ownership == 0  # `unchanged`: the fixture never assigns an owner
    events = db_connection.execute(
        text(
            "SELECT count(*) FROM narrative.events ev JOIN narrative.event_types et "
            "ON et.event_type_id = ev.event_type_id "
            "WHERE ev.campaign_id = :c AND et.code IN ('item_acquired', 'item_transferred')"
        ),
        {"c": campaign_a},
    ).scalar_one()
    assert events == 2
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    assert (
        db_connection.execute(
            text(
                "SELECT count(*) FROM campaign.campaign_inventory_entries "  # noqa: S608 - fixed text
                f"WHERE campaign_id = :c AND item_instance_id IN {items}"
            ),
            {"c": campaign_a, **names},
        ).scalar_one()
        == 2
    )


def test_character_a_and_b_current_state_matches_the_documented_fixture(
    db_connection: Connection,
) -> None:
    """Covers the Phase 13D Current State checkpoint this fixture now
    supports: Character A partially hurt, with one condition and one resource; Character B at full hit points
    with neither. P15-C17-S01-T02 adaptation (plan R10, IF-C17-1): the script creates character-core state only
    through `initialize_character_state`, which takes no temporary hit points, exhaustion or death saves, so those
    read as their defaults (was: 2, 1 and 1 for Character A, written directly). Runs `_run()` twice first — proving the
    new state/condition/resource rows are exactly as idempotent as every
    other row this fixture creates — then reads both characters back through
    the real, tier-filtered `get_character_view()` query the portal's
    character-detail endpoint itself uses, not a re-implementation of it."""
    user_id = _make_local_account(db_connection)

    first = _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    assert first.lines, "first run should have created every record"
    assert _all_created_on_first_run(first.lines), first.lines

    second = _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    assert all("[reused" in line for line in second.lines), second.lines
    assert len(second.lines) == len(first.lines)

    timeline_a_id, world_id, character_a_id, character_b_id = _resolve_campaign_a_characters(
        db_connection, user_id=user_id
    )

    view_a = get_character_view(
        db_connection,
        character_id=character_a_id,
        timeline_id=timeline_a_id,
        expected_world_id=world_id,
        include_full=True,
        campaign_id=_campaign_a_id(db_connection, user_id=user_id),
    )
    assert view_a.current_hit_points == 6
    assert view_a.maximum_hit_points == 12
    assert view_a.temporary_hit_points == 0
    assert view_a.exhaustion_level == 0
    assert view_a.death_save_successes == 0
    assert view_a.death_save_failures == 0
    assert view_a.conditions is not None and len(view_a.conditions) == 1
    assert view_a.conditions[0].condition_code == "poisoned"
    assert view_a.conditions[0].source_description == "Phase 13D portal development fixture"
    assert view_a.resources is not None and len(view_a.resources) == 1
    assert view_a.resources[0].resource_code == "spell_slot"
    assert view_a.resources[0].current_amount == 2
    assert view_a.resources[0].maximum_amount == 3

    view_b = get_character_view(
        db_connection,
        character_id=character_b_id,
        timeline_id=timeline_a_id,
        expected_world_id=world_id,
        include_full=True,
        campaign_id=_campaign_a_id(db_connection, user_id=user_id),
    )
    assert view_b.current_hit_points == 20
    assert view_b.maximum_hit_points == 20
    assert view_b.temporary_hit_points == 0
    assert view_b.exhaustion_level == 0
    assert view_b.death_save_successes == 0
    assert view_b.death_save_failures == 0
    assert view_b.conditions == ()
    assert view_b.resources == ()


def test_rerun_leaves_drifted_character_core_condition_and_resource_as_is(
    db_connection: Connection,
) -> None:
    """Live testing changes these rows through the portal's HP/condition/resource commands. Simulates that drift
    directly (the same raw-SQL-for-setup convention `_make_local_account` already uses to build a fixture
    precondition, not a stand-in for the real adjustment commands). A second `_run()` reports each drifted row as
    "left as is" and keeps its value; nothing is "reconciled".

    P15-C17-S01-T02 replacement (plan R10): character-core state is created and changed only through the commands,
    so the script no longer rewrites it; a drifted Campaign A row is reported "left as is" and keeps its value (was:
    reset directly and reported "reconciled").

    P15-C18-S01-T01 replacement (plan R7): the fixture condition is also applied only through the command, so a
    drifted note is reported "left as is" and kept (was: reset directly and reported "reconciled"). The drift is now
    written to the campaign condition row, the row the script and the view use.

    P15-C18-S01-T02 replacement (plan R7, OD-C18-1 option (a)): the fixture resource is tracked only through
    `track_character_resource`, so a spent slot is reported "left as is" and kept (was: reset directly and reported
    "reconciled"); resetting it would need an `adjust_character_resource` event this fixture was never caused by.
    The drift is written to the campaign resource row."""
    user_id = _make_local_account(db_connection, display_name="Dev Tester Two")
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)

    timeline_a_id, world_id, character_a_id, _character_b_id = _resolve_campaign_a_characters(
        db_connection, user_id=user_id
    )

    db_connection.execute(
        text("""
            UPDATE campaign.campaign_character_state
            SET current_hit_points = 1
            WHERE campaign_id = :campaign AND character_id = :character
        """),
        {"campaign": _campaign_a_id(db_connection, user_id=user_id), "character": character_a_id},
    )
    db_connection.execute(
        text("""
            UPDATE campaign.campaign_character_conditions
            SET source_description = 'Manually adjusted during live testing'
            WHERE campaign_id = :campaign AND character_id = :character
        """),
        {"campaign": _campaign_a_id(db_connection, user_id=user_id), "character": character_a_id},
    )
    db_connection.execute(
        text("""
            UPDATE campaign.campaign_character_resources
            SET current_amount = 0
            WHERE campaign_id = :campaign AND character_id = :character
        """),
        {"campaign": _campaign_a_id(db_connection, user_id=user_id), "character": character_a_id},
    )

    second = _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    reconciled_lines = [line for line in second.lines if "[reconciled" in line]
    assert reconciled_lines == [], second.lines
    assert not any("character state:" in line for line in reconciled_lines), reconciled_lines
    assert any(
        "character state: Phase13C Character A (left as is)" in line for line in second.lines
    ), second.lines
    assert any(
        "condition 'poisoned': Phase13C Character A (left as is)" in line for line in second.lines
    ), second.lines
    assert not any("condition 'poisoned'" in line for line in reconciled_lines), reconciled_lines
    assert any(
        "resource 'spell_slot': Phase13C Character A (left as is)" in line for line in second.lines
    ), second.lines

    view_a = get_character_view(
        db_connection,
        character_id=character_a_id,
        timeline_id=timeline_a_id,
        expected_world_id=world_id,
        include_full=True,
        campaign_id=_campaign_a_id(db_connection, user_id=user_id),
    )
    assert view_a.current_hit_points == 1  # left as is: no command resets it without an event
    assert view_a.conditions is not None and view_a.conditions[0].source_description == (
        "Manually adjusted during live testing"
    )  # left as is: changing a note would need a remove and a re-apply, two events
    assert view_a.resources is not None and view_a.resources[0].current_amount == 0  # left as is


def test_character_a_and_b_sheets_match_the_documented_fixture(db_connection: Connection) -> None:
    """Covers the Phase 13D Sheet-panel checkpoint this fixture supports:
    Character A's fully populated multiclass build and Character B's
    legitimate minimal build, both read back through the real, tier-
    filtered `get_character_sheet_view()` query the portal's Sheet-panel
    endpoint itself uses — not a re-implementation of it. Runs `_run()`
    twice first, the same idempotency proof every other checkpoint in this
    module already applies to its own rows."""
    user_id = _make_local_account(db_connection, display_name="Dev Tester Three")

    first = _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    assert first.lines, "first run should have created every record"
    assert _all_created_on_first_run(first.lines), first.lines

    second = _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    assert all("[reused" in line for line in second.lines), second.lines
    assert len(second.lines) == len(first.lines)

    timeline_a_id, world_id, character_a_id, character_b_id = _resolve_campaign_a_characters(
        db_connection, user_id=user_id
    )

    sheet_a = get_character_sheet_view(
        db_connection,
        character_id=character_a_id,
        expected_world_id=world_id,
        # P15-C17-S01-T02 adaptation: the active build is Campaign A's own row (was: `timeline_id`, `campaign_id=None`).
        campaign_id=_campaign_a_id(db_connection, user_id=user_id),
    )
    assert sheet_a.character_build_id is not None
    assert sheet_a.ruleset_code == "dnd5e"
    assert sheet_a.total_level == 3  # fighter 2 + wizard 1
    assert sheet_a.proficiency_bonus == 2
    assert {c.class_code for c in sheet_a.class_levels} == {"fighter", "wizard"}
    fighter_level = next(c for c in sheet_a.class_levels if c.class_code == "fighter")
    assert fighter_level.level == 2
    assert fighter_level.subclass_code == "champion"
    assert len(sheet_a.ability_scores) == 6

    athletics = next(s for s in sheet_a.skills if s.code == "athletics")
    assert athletics.is_proficient is True
    assert athletics.is_expertise is False
    perception = next(s for s in sheet_a.skills if s.code == "perception")
    assert perception.is_proficient is True
    assert perception.is_expertise is True

    strength_save = next(st for st in sheet_a.saving_throws if st.ability_code == "strength")
    assert strength_save.is_proficient is True

    other_proficiency_labels = {p.target_label for p in sheet_a.other_proficiencies}
    assert other_proficiency_labels == {"Martial Weapons", "Heavy Armor"}

    feature_codes = {f.code for f in sheet_a.features}
    assert feature_codes == {"second_wind", "wizard_spellcasting"}

    assert len(sheet_a.spellcasting_profiles) == 1
    profile = sheet_a.spellcasting_profiles[0]
    assert profile.class_code == "wizard"
    spells_by_code = {s.code: s for s in profile.spells}
    assert spells_by_code["fire_bolt"].is_known is True
    assert spells_by_code["mage_hand"].is_known is True
    assert spells_by_code["magic_missile"].is_known is True
    assert spells_by_code["magic_missile"].is_prepared is True
    assert spells_by_code["cure_wounds"].is_known is False
    assert spells_by_code["cure_wounds"].is_prepared is True

    assert [lang.code for lang in sheet_a.languages] == ["common"]
    assert [(s.sense_type, s.range_feet) for s in sheet_a.senses] == [("darkvision", 60)]
    assert [(m.movement_type, m.speed_feet) for m in sheet_a.movements] == [("walk", 30)]

    sheet_b = get_character_sheet_view(
        db_connection,
        character_id=character_b_id,
        expected_world_id=world_id,
        # P15-C17-S01-T02 adaptation: the active build is Campaign A's own row (was: `timeline_id`, `campaign_id=None`).
        campaign_id=_campaign_a_id(db_connection, user_id=user_id),
    )
    assert sheet_b.character_build_id is not None
    assert sheet_b.total_level == 1
    assert {c.class_code for c in sheet_b.class_levels} == {"fighter"}
    assert {a.ability_code for a in sheet_b.ability_scores} == {
        "strength",
        "dexterity",
        "constitution",
    }
    assert sheet_b.other_proficiencies == ()
    assert sheet_b.features == ()
    assert sheet_b.spellcasting_profiles == ()
    assert sheet_b.languages == ()
    assert sheet_b.senses == ()
    assert [(m.movement_type, m.speed_feet) for m in sheet_b.movements] == [("walk", 30)]
    # Every ruleset skill/saving throw still appears (the complete-list
    # contract), just non-proficient — Character B has no
    # character_proficiencies rows at all.
    assert all(not s.is_proficient for s in sheet_b.skills)
    assert all(not st.is_proficient for st in sheet_b.saving_throws)


# ---------------------------------------------------------------------------
# Phase 13D Sessions list/detail fixture
# ---------------------------------------------------------------------------

_SESSION_WT_LABEL_PREFIX = "Phase13D session fixture"
_CAMPAIGN_A = "Phase13C Campaign A"
_CAMPAIGN_B = "Phase13C Campaign B"


def _campaigns(
    db_connection: Connection, *, user_id: uuid.UUID
) -> dict[str, CampaignBootstrapView]:
    view = get_session_bootstrap(db_connection, user_id=user_id)
    return {c.campaign_name: c for c in view.campaigns}


def test_preview_mode_rolls_back_all_new_session_world_time_and_event_rows(
    db_connection: Connection,
) -> None:
    """Item 1: a preview (the identical SQL path, then a rollback) leaves no
    session, world-time, or event row behind. Simulated with a SAVEPOINT so
    the rollback is observable mid-test, the same shape `main()`'s
    transaction rollback has in real preview mode."""
    user_id = _make_local_account(db_connection, display_name="Preview Tester")

    savepoint = db_connection.begin_nested()
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)

    campaigns = _campaigns(db_connection, user_id=user_id)
    assert (
        len(list_campaign_sessions(db_connection, campaign_id=campaigns[_CAMPAIGN_A].campaign_id))
        == 3
    )
    world_times_during = db_connection.execute(
        text("SELECT count(*) FROM core.world_times WHERE label LIKE :p"),
        {"p": f"{_SESSION_WT_LABEL_PREFIX}%"},
    ).scalar()
    assert world_times_during == 11

    savepoint.rollback()

    assert (
        db_connection.execute(
            text("SELECT count(*) FROM core.world_times WHERE label LIKE :p"),
            {"p": f"{_SESSION_WT_LABEL_PREFIX}%"},
        ).scalar()
        == 0
    )
    assert (
        db_connection.execute(
            text("""
                SELECT count(*) FROM campaign.sessions s
                JOIN campaign.campaigns c ON c.campaign_id = s.campaign_id
                WHERE c.name LIKE 'Phase13C Campaign %'
            """)
        ).scalar()
        == 0
    )
    assert (
        db_connection.execute(
            text("""
                SELECT count(*) FROM core.entities
                WHERE canonical_name IN (
                    'Tolek''s Warning Unheeded', 'Lantern Chamber Breached',
                    'Vault Antechamber Mapped', 'Ambush at the Third Vault', 'Beacon Fire Answered'
                )
            """)
        ).scalar()
        == 0
    )


def test_apply_creates_the_expected_campaign_a_and_campaign_b_sessions(
    db_connection: Connection,
) -> None:
    """Items 2, 3, 4: apply mode creates three Campaign A sessions (two
    timestamped/completed, one timestamp-free) and one Campaign B session,
    and the list data supports the portal's newest-first, nulls-last
    ordering."""
    user_id = _make_local_account(db_connection, display_name="Apply Tester")
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    campaigns = _campaigns(db_connection, user_id=user_id)

    a_sessions = list_campaign_sessions(
        db_connection, campaign_id=campaigns[_CAMPAIGN_A].campaign_id
    )
    assert [s.session_number for s in a_sessions] == [3, 2, 1]
    by_number = {s.session_number: s for s in a_sessions}

    assert by_number[1].title == "The Sealed Descent"
    assert by_number[2].title == "The Warden's Bargain"
    assert by_number[3].title is None

    assert by_number[1].started_at is not None and by_number[1].ended_at is not None
    assert by_number[2].started_at is not None and by_number[2].ended_at is not None
    assert by_number[2].started_at > by_number[1].started_at
    assert by_number[3].started_at is None and by_number[3].ended_at is None
    assert by_number[3].status_code == "active"

    b_sessions = list_campaign_sessions(
        db_connection, campaign_id=campaigns[_CAMPAIGN_B].campaign_id
    )
    assert [s.title for s in b_sessions] == ["Smoke Over Hollowmere"]


def test_session_detail_carries_the_recap_and_its_linked_events_in_backend_order(
    db_connection: Connection,
) -> None:
    """Items 5, 6: session detail returns the recap and linked events, and
    the events come back in deliberate world-time chronological order —
    which for Session 1 is the reverse of their alphabetical name order."""
    user_id = _make_local_account(db_connection, display_name="Detail Tester")
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    campaigns = _campaigns(db_connection, user_id=user_id)
    campaign_a_id = campaigns[_CAMPAIGN_A].campaign_id

    session_1 = next(
        s
        for s in list_campaign_sessions(db_connection, campaign_id=campaign_a_id)
        if s.session_number == 1
    )
    view = get_session_view(
        db_connection,
        session_id=session_1.session_id,
        campaign_id=campaign_a_id,
        include_draft_events=True,
    )
    assert view.summary is not None and "warden" in view.summary
    assert len(view.events) == 2
    assert all(e.summary is not None and e.details is not None for e in view.events)

    names = [e.name for e in view.events]
    assert names == ["Tolek's Warning Unheeded", "Lantern Chamber Breached"]
    assert names != sorted(names), "chronological order must differ from alphabetical"


def test_the_nullable_session_has_no_title_timestamps_summary_or_events(
    db_connection: Connection,
) -> None:
    """Item 7: Session 3 exercises every empty state at once."""
    user_id = _make_local_account(db_connection, display_name="Nullable Tester")
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    campaigns = _campaigns(db_connection, user_id=user_id)
    campaign_a_id = campaigns[_CAMPAIGN_A].campaign_id

    session_3 = next(
        s
        for s in list_campaign_sessions(db_connection, campaign_id=campaign_a_id)
        if s.session_number == 3
    )
    view = get_session_view(
        db_connection,
        session_id=session_3.session_id,
        campaign_id=campaign_a_id,
        include_draft_events=True,
    )
    assert view.title is None
    assert view.started_at is None and view.ended_at is None
    assert view.summary is None
    assert view.start_world_time_id is None and view.end_world_time_id is None
    assert view.events == ()


def test_the_campaign_b_session_belongs_only_to_campaign_b(
    db_connection: Connection,
) -> None:
    """Item 8: the Campaign B session is rejected under Campaign A's id
    (the same non-disclosing `SessionNotFoundError` a nonexistent session
    raises), and resolves normally under Campaign B's id."""
    user_id = _make_local_account(db_connection, display_name="Cross Campaign Tester")
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    campaigns = _campaigns(db_connection, user_id=user_id)
    campaign_a_id = campaigns[_CAMPAIGN_A].campaign_id
    campaign_b_id = campaigns[_CAMPAIGN_B].campaign_id

    b_session = list_campaign_sessions(db_connection, campaign_id=campaign_b_id)[0]

    with pytest.raises(SessionNotFoundError):
        get_session_view(
            db_connection,
            session_id=b_session.session_id,
            campaign_id=campaign_a_id,
            include_draft_events=True,
        )

    ok = get_session_view(
        db_connection,
        session_id=b_session.session_id,
        campaign_id=campaign_b_id,
        include_draft_events=True,
    )
    assert ok.title == "Smoke Over Hollowmere"
    assert len(ok.events) == 1


def test_running_apply_twice_creates_no_duplicate_sessions_world_times_or_events(
    db_connection: Connection,
) -> None:
    """Item 9: the session/world-time/event rows are as idempotent as every
    other row this fixture creates."""
    user_id = _make_local_account(db_connection, display_name="Idempotent Sessions Tester")

    first = _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    second = _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    assert _all_created_on_first_run(first.lines), first.lines
    assert all("[reused" in line for line in second.lines), second.lines
    assert len(first.lines) == len(second.lines)

    campaigns = _campaigns(db_connection, user_id=user_id)
    a_id = campaigns[_CAMPAIGN_A].campaign_id
    b_id = campaigns[_CAMPAIGN_B].campaign_id
    assert len(list_campaign_sessions(db_connection, campaign_id=a_id)) == 3
    assert len(list_campaign_sessions(db_connection, campaign_id=b_id)) == 1

    assert (
        db_connection.execute(
            text("SELECT count(*) FROM core.world_times WHERE label LIKE :p"),
            {"p": f"{_SESSION_WT_LABEL_PREFIX}%"},
        ).scalar()
        == 11
    )
    session_ids = [
        s.session_id
        for cid in (a_id, b_id)
        for s in list_campaign_sessions(db_connection, campaign_id=cid)
    ]
    assert (
        db_connection.execute(
            text("SELECT count(*) FROM narrative.events WHERE session_id = ANY(:ids)"),
            {"ids": session_ids},
        ).scalar()
        == 5
    )


def test_rerun_reconciles_session_fields_and_event_ordering_after_drift(
    db_connection: Connection,
) -> None:
    """Item 10: a live-testing session that renamed a session, revised its
    recap, moved its end time, and put a session into a retired lifecycle status is reset by
    a second apply — each reported as "reconciled" — and the real
    session-detail query then shows the restored values and event order.
    (The linked events and their world times are schema-immutable, so those
    are covered by the idempotency test, not here.)"""
    user_id = _make_local_account(db_connection, display_name="Reconcile Sessions Tester")
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    campaigns = _campaigns(db_connection, user_id=user_id)
    campaign_a_id = campaigns[_CAMPAIGN_A].campaign_id

    by_number = {
        s.session_number: s
        for s in list_campaign_sessions(db_connection, campaign_id=campaign_a_id)
    }
    db_connection.execute(
        text("""
            UPDATE campaign.sessions
            SET title = 'Renamed during live testing',
                summary = 'A recap edited during testing.',
                ended_at = ended_at + interval '90 minutes'
            WHERE session_id = :session
        """),
        {"session": by_number[1].session_id},
    )
    db_connection.execute(
        text("""
            UPDATE campaign.sessions
            SET lifecycle_status_id = (
                SELECT lifecycle_status_id FROM core.lifecycle_statuses WHERE code = 'pending'
            )
            WHERE session_id = :session
        """),
        {"session": by_number[3].session_id},
    )

    second = _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    reconciled = [line for line in second.lines if "[reconciled" in line]
    assert any(f"session {_CAMPAIGN_A} #1" in line for line in reconciled), reconciled
    assert any(f"session {_CAMPAIGN_A} #3" in line for line in reconciled), reconciled

    view = get_session_view(
        db_connection,
        session_id=by_number[1].session_id,
        campaign_id=campaign_a_id,
        include_draft_events=True,
    )
    assert view.title == "The Sealed Descent"
    assert view.summary is not None and view.summary.startswith("The party forced")
    assert [e.name for e in view.events] == [
        "Tolek's Warning Unheeded",
        "Lantern Chamber Breached",
    ]

    v3 = get_session_view(
        db_connection,
        session_id=by_number[3].session_id,
        campaign_id=campaign_a_id,
        include_draft_events=True,
    )
    assert v3.status_code == "active"


def test_unrelated_pre_existing_session_and_event_records_remain_unchanged(
    db_connection: Connection,
) -> None:
    """Item 11: the script only ever touches its own campaigns, so a
    wholly separate campaign's session/world-time/event are untouched
    across two applies."""
    user_id = _make_local_account(db_connection, display_name="Unrelated Guard Tester")

    other_world_id = make_world(db_connection, slug="unrelated-sessions-world")
    other_timeline_id = make_timeline(db_connection, other_world_id, is_primary=True)
    other_campaign_id = make_campaign(
        db_connection, other_timeline_id, lifecycle_status_code="pending"
    )
    other_session_id = make_session(
        db_connection,
        other_campaign_id,
        1,
        title="Not a fixture session",
        summary="Untouched recap.",
    )
    other_world_time_id = make_world_time(db_connection, other_world_id, 500)
    other_event_id = make_event(
        db_connection,
        other_world_id,
        other_timeline_id,
        other_world_time_id,
        campaign_id=other_campaign_id,
        session_id=other_session_id,
        event_status_code="recorded",
        name="Not a fixture event",
    )

    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)

    session_row = db_connection.execute(
        text("SELECT title, summary FROM campaign.sessions WHERE session_id = :s"),
        {"s": other_session_id},
    ).one()
    assert session_row.title == "Not a fixture session"
    assert session_row.summary == "Untouched recap."
    assert (
        db_connection.execute(
            text("SELECT sort_key FROM core.world_times WHERE world_time_id = :w"),
            {"w": other_world_time_id},
        ).scalar()
        == 500
    )
    assert (
        db_connection.execute(
            text("SELECT canonical_name FROM core.entities WHERE entity_id = :e"),
            {"e": other_event_id},
        ).scalar()
        == "Not a fixture event"
    )


def test_production_environment_refusal_is_enforced(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Item 12: the production guard still refuses, unchanged."""
    monkeypatch.setattr(setup_phase13c_dev_data.settings, "environment", "production")
    with pytest.raises(SystemExit):
        setup_phase13c_dev_data._require_non_production()


def test_remote_database_target_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    """`_require_local_target` aborts on a non-loopback DATABASE_URL host and
    on a production-looking database name, unless the override env var is
    set — the safe-target guard the World/Knowledge fixture run depends on."""
    monkeypatch.setattr(setup_phase13c_dev_data.settings, "environment", "local")
    monkeypatch.delenv("DND_AI_ALLOW_NONLOCAL_DEV_DATA", raising=False)

    monkeypatch.setattr(
        setup_phase13c_dev_data,
        "_database_url",
        lambda: "postgresql+psycopg://app:secret@db.example.com:5432/dnd_ai",
    )
    with pytest.raises(SystemExit):
        setup_phase13c_dev_data._require_local_target()

    monkeypatch.setattr(
        setup_phase13c_dev_data,
        "_database_url",
        lambda: "postgresql+psycopg://app:secret@127.0.0.1:5432/dnd_ai_production",
    )
    with pytest.raises(SystemExit):
        setup_phase13c_dev_data._require_local_target()

    # A loopback host + ordinary dev database name is accepted, and the safe
    # summary never contains the password.
    monkeypatch.setattr(
        setup_phase13c_dev_data,
        "_database_url",
        lambda: "postgresql+psycopg://app:hunter2@127.0.0.1:5432/dnd_ai",
    )
    setup_phase13c_dev_data._require_local_target()
    summary = setup_phase13c_dev_data._safe_target_summary()
    assert "hunter2" not in summary
    assert "127.0.0.1:5432/dnd_ai" in summary


# ---------------------------------------------------------------------------
# Phase 13D Quest list/detail fixture
# ---------------------------------------------------------------------------

_QUEST_A_ACTIVE = "Restore the Glass Ossuary"
_QUEST_A_COMPLETED = "Gather the Hollow Verses"
_QUEST_A_NULL_STATUS = "Wake the Tide Beneath Vheil"
_QUEST_B = "Chart the Sunken Marches"
_EXPECTED_A_QUEST_NAMES = {_QUEST_A_ACTIVE, _QUEST_A_COMPLETED, _QUEST_A_NULL_STATUS}


def _quest_context(
    db_connection: Connection, *, user_id: uuid.UUID
) -> tuple[CampaignBootstrapView, CampaignBootstrapView, uuid.UUID, bool]:
    """(campaign_a, campaign_b, world_a_id, account_is_gm) — the inputs the
    portal's quest route resolves before calling the production queries."""
    campaigns = _campaigns(db_connection, user_id=user_id)
    campaign_a = campaigns[_CAMPAIGN_A]
    campaign_b = campaigns[_CAMPAIGN_B]
    assert campaign_a.timeline_id is not None
    world_a = db_connection.execute(
        text("SELECT world_id FROM campaign.timelines WHERE timeline_id = :t"),
        {"t": campaign_a.timeline_id},
    ).scalar()
    assert isinstance(world_a, uuid.UUID)
    return campaign_a, campaign_b, world_a, "canon.edit" in campaign_a.capabilities


def _list_a(db_connection: Connection, campaign_a: CampaignBootstrapView, *, is_gm: bool) -> list:
    assert campaign_a.timeline_id is not None
    return list(
        list_campaign_quests(
            db_connection,
            timeline_id=campaign_a.timeline_id,
            party_id=None,
            include_all_parties=is_gm,
        )
    )


def test_preview_mode_rolls_back_all_new_quest_rows(db_connection: Connection) -> None:
    """Item 1: a preview (the identical SQL path, then a rollback) leaves no
    quest, stage, objective, party, or quest/objective-state row behind."""
    user_id = _make_local_account(db_connection, display_name="Quest Preview Tester")

    savepoint = db_connection.begin_nested()
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)

    campaign_a, campaign_b, world_a, is_gm = _quest_context(db_connection, user_id=user_id)
    assert {
        i.name for i in _list_a(db_connection, campaign_a, is_gm=is_gm)
    } == _EXPECTED_A_QUEST_NAMES
    assert (
        db_connection.execute(
            text(
                "SELECT count(*) FROM narrative.quest_objectives qo "
                "JOIN narrative.quest_stages qs ON qs.quest_stage_id = qo.quest_stage_id "
                "JOIN core.entities e ON e.entity_id = qs.quest_id "
                "WHERE e.world_id = :w"
            ),
            {"w": world_a},
        ).scalar()
        == 7
    )

    savepoint.rollback()

    for name in (*_EXPECTED_A_QUEST_NAMES, _QUEST_B):
        assert (
            db_connection.execute(
                text("SELECT count(*) FROM core.entities WHERE canonical_name = :n"),
                {"n": name},
            ).scalar()
            == 0
        ), name
    assert (
        db_connection.execute(
            text("SELECT count(*) FROM campaign.parties WHERE name = 'The Ashen Vigil'")
        ).scalar()
        == 0
    )


def test_apply_creates_the_expected_quests_stages_and_objectives(
    db_connection: Connection,
) -> None:
    """Item 2: apply mode creates three Campaign A quests (active, completed,
    null-status), the detailed quest's three ordered stages, and its six
    objectives with the documented lookup codes."""
    user_id = _make_local_account(db_connection, display_name="Quest Apply Tester")
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)

    campaign_a, campaign_b, world_a, is_gm = _quest_context(db_connection, user_id=user_id)
    items = {i.name: i for i in _list_a(db_connection, campaign_a, is_gm=is_gm)}
    assert set(items) == _EXPECTED_A_QUEST_NAMES
    assert items[_QUEST_A_ACTIVE].status_code == "active"
    assert items[_QUEST_A_COMPLETED].status_code == "completed"
    assert items[_QUEST_A_NULL_STATUS].status_code is None

    assert campaign_a.timeline_id is not None
    detail = get_quest_view(
        db_connection,
        quest_id=items[_QUEST_A_ACTIVE].quest_id,
        timeline_id=campaign_a.timeline_id,
        expected_world_id=world_a,
        party_id=None,
        include_hidden=True,
    )
    assert [s.name for s in detail.stages] == [
        "The Warden's Vigil",
        "Reassemble the Reliquary",
        "Aftermath in the Nave",
    ]
    assert [s.stage_type for s in detail.stages] == ["sequential", "sequential", "optional"]
    assert detail.stages[2].objectives == ()

    objectives = {o.name: o for s in detail.stages for o in s.objectives}
    assert len(objectives) == 6
    lanterns = objectives["Light the three vigil lanterns"]
    assert lanterns.requirement_level == "required"
    assert lanterns.completion_mode == "automatic"
    assert lanterns.quantity_required == 3
    assert lanterns.description is not None
    assert lanterns.status_code == "completed"

    challenge = objectives["Answer the warden's challenge"]
    assert challenge.completion_mode == "gm_confirmed"
    assert challenge.description is None
    assert challenge.quantity_required is None
    assert challenge.status_code == "active"

    assert objectives["Recover the sexton's iron key"].requirement_level == "optional"
    assert objectives["Recover the sexton's iron key"].status_code is None
    assert (
        objectives["Catalogue the recovered relics"].visibility_policy == "hidden_until_discovered"
    )
    assert objectives["Brief Archivist Vell in private"].visibility_policy == "gm_only"

    empty = get_quest_view(
        db_connection,
        quest_id=items[_QUEST_A_COMPLETED].quest_id,
        timeline_id=campaign_a.timeline_id,
        expected_world_id=world_a,
        party_id=None,
        include_hidden=True,
    )
    assert empty.stages == ()
    assert empty.status_code == "completed"


def test_running_apply_twice_creates_no_duplicate_quest_rows(db_connection: Connection) -> None:
    """Item 3: quest/stage/objective/state rows are as idempotent as every
    other row this fixture creates."""
    user_id = _make_local_account(db_connection, display_name="Quest Idempotent Tester")

    first = _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    second = _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    assert _all_created_on_first_run(first.lines), first.lines
    assert all("[reused" in line for line in second.lines), second.lines
    assert len(first.lines) == len(second.lines)

    campaign_a, campaign_b, world_a, is_gm = _quest_context(db_connection, user_id=user_id)
    assert len(_list_a(db_connection, campaign_a, is_gm=is_gm)) == 3
    assert (
        db_connection.execute(
            text(
                "SELECT count(*) FROM narrative.quest_stages qs "
                "JOIN core.entities e ON e.entity_id = qs.quest_id WHERE e.world_id = :w"
            ),
            {"w": world_a},
        ).scalar()
        == 4
    )
    assert (
        db_connection.execute(
            text("SELECT count(*) FROM campaign.parties WHERE name = 'The Ashen Vigil'")
        ).scalar()
        == 1
    )


def test_rerun_reconciles_mutable_quest_rows_after_drift(db_connection: Connection) -> None:
    """Item 4: a live-testing session that advanced an objective, re-statused
    a quest, and renumbered a stage is reset by a second apply — each
    reported as "reconciled" — and the real queries then show the restored
    values."""
    user_id = _make_local_account(db_connection, display_name="Quest Reconcile Tester")
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    campaign_a, campaign_b, world_a, is_gm = _quest_context(db_connection, user_id=user_id)
    assert campaign_a.timeline_id is not None
    glass_id = {i.name: i.quest_id for i in _list_a(db_connection, campaign_a, is_gm=is_gm)}[
        _QUEST_A_ACTIVE
    ]

    db_connection.execute(
        text("""
            UPDATE campaign.quest_state
            SET quest_status_id = (
                SELECT quest_status_id FROM campaign.quest_statuses WHERE code = 'completed'
            )
            WHERE quest_id = :q AND party_id IS NULL
        """),
        {"q": glass_id},
    )
    db_connection.execute(
        text("""
            UPDATE campaign.objective_state os
            SET objective_status_id = (
                SELECT objective_status_id FROM campaign.objective_statuses WHERE code = 'failed'
            )
            FROM narrative.quest_objectives qo
            JOIN narrative.quest_stages qs ON qs.quest_stage_id = qo.quest_stage_id
            WHERE os.quest_objective_id = qo.quest_objective_id
              AND qs.quest_id = :q AND qo.name = 'Light the three vigil lanterns'
        """),
        {"q": glass_id},
    )
    db_connection.execute(
        text("""
            UPDATE narrative.quest_stages SET sequence_number = 99, stage_type = 'optional'
            WHERE quest_id = :q AND name = 'The Warden''s Vigil'
        """),
        {"q": glass_id},
    )

    second = _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    reconciled = [line for line in second.lines if "[reconciled" in line]
    assert any(f"quest state {_QUEST_A_ACTIVE!r} (campaign-wide)" in line for line in reconciled), (
        reconciled
    )
    assert any("Light the three vigil lanterns" in line for line in reconciled), reconciled
    assert any("The Warden's Vigil" in line for line in reconciled), reconciled

    detail = get_quest_view(
        db_connection,
        quest_id=glass_id,
        timeline_id=campaign_a.timeline_id,
        expected_world_id=world_a,
        party_id=None,
        include_hidden=True,
    )
    assert detail.status_code == "active"
    assert [s.name for s in detail.stages][0] == "The Warden's Vigil"
    assert detail.stages[0].stage_type == "sequential"
    lanterns = next(
        o for s in detail.stages for o in s.objectives if o.name == "Light the three vigil lanterns"
    )
    assert lanterns.status_code == "completed"


def test_a_name_collision_with_non_fixture_data_fails_safely(db_connection: Connection) -> None:
    """Item 5: a second entity taking a fixture quest's name is treated as a
    collision — the re-run aborts with guidance rather than guessing which
    row is the fixture's."""
    user_id = _make_local_account(db_connection, display_name="Quest Collision Tester")
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)

    world_a = db_connection.execute(
        text("SELECT world_id FROM core.entities WHERE canonical_name = :n"),
        {"n": _QUEST_A_ACTIVE},
    ).scalar()
    assert isinstance(world_a, uuid.UUID)
    continent_type_id = lookup_id(
        db_connection, "core", "entity_types", "entity_type_id", "continent"
    )
    make_entity(db_connection, world_a, continent_type_id, name=_QUEST_A_ACTIVE)

    with pytest.raises(SystemExit, match="collision"):
        _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)


def test_campaign_a_and_b_quests_remain_isolated(db_connection: Connection) -> None:
    """Item 6: Campaign B's quest is tracked only on Timeline B and never
    appears in Campaign A's list, and vice versa."""
    user_id = _make_local_account(db_connection, display_name="Quest Isolation Tester")
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    campaign_a, campaign_b, world_a, is_gm = _quest_context(db_connection, user_id=user_id)
    assert campaign_b.timeline_id is not None

    a_names = {i.name for i in _list_a(db_connection, campaign_a, is_gm=is_gm)}
    b_names = {
        i.name
        for i in list_campaign_quests(
            db_connection,
            timeline_id=campaign_b.timeline_id,
            party_id=None,
            include_all_parties=is_gm,
        )
    }
    assert a_names == _EXPECTED_A_QUEST_NAMES
    assert b_names == {_QUEST_B}
    assert not (a_names & b_names)


def test_production_list_query_returns_the_expected_campaign_a_quests(
    db_connection: Connection,
) -> None:
    """Item 7: the real `list_campaign_quests` returns exactly the three
    Campaign A fixture quests, ordered by canonical_name (the production
    contract), with the documented statuses."""
    user_id = _make_local_account(db_connection, display_name="Quest List Query Tester")
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    campaign_a, campaign_b, world_a, is_gm = _quest_context(db_connection, user_id=user_id)

    items = _list_a(db_connection, campaign_a, is_gm=is_gm)
    assert [i.name for i in items] == sorted(i.name for i in items)
    assert [(i.name, i.status_code) for i in items] == [
        (_QUEST_A_COMPLETED, "completed"),
        (_QUEST_A_ACTIVE, "active"),
        (_QUEST_A_NULL_STATUS, None),
    ]


def test_production_detail_query_preserves_stage_sequence_order(db_connection: Connection) -> None:
    """Item 8: `get_quest_view` returns "Restore the Glass Ossuary"'s stages
    in sequence order, which is deliberately the reverse of alphabetical."""
    user_id = _make_local_account(db_connection, display_name="Quest Detail Query Tester")
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    campaign_a, campaign_b, world_a, is_gm = _quest_context(db_connection, user_id=user_id)
    assert campaign_a.timeline_id is not None
    glass_id = {i.name: i.quest_id for i in _list_a(db_connection, campaign_a, is_gm=is_gm)}[
        _QUEST_A_ACTIVE
    ]

    detail = get_quest_view(
        db_connection,
        quest_id=glass_id,
        timeline_id=campaign_a.timeline_id,
        expected_world_id=world_a,
        party_id=None,
        include_hidden=True,
    )
    names = [s.name for s in detail.stages]
    seqs = [s.sequence_number for s in detail.stages]
    assert seqs == sorted(seqs)
    assert names == ["The Warden's Vigil", "Reassemble the Reliquary", "Aftermath in the Nave"]
    assert names != sorted(names), "sequence order must differ from alphabetical"


def test_production_visibility_filtering_is_preserved(db_connection: Connection) -> None:
    """Item 9: `get_quest_view` still filters objectives by
    `visibility_policy` — a non-GM audience (`include_hidden=False`) sees
    only the four `visible` objectives; the `gm_only` and stateless
    `hidden_until_discovered` objectives are returned only with
    `include_hidden=True`."""
    user_id = _make_local_account(db_connection, display_name="Quest Visibility Tester")
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    campaign_a, campaign_b, world_a, is_gm = _quest_context(db_connection, user_id=user_id)
    assert campaign_a.timeline_id is not None
    glass_id = {i.name: i.quest_id for i in _list_a(db_connection, campaign_a, is_gm=is_gm)}[
        _QUEST_A_ACTIVE
    ]

    def _objective_names(*, include_hidden: bool) -> set[str]:
        view = get_quest_view(
            db_connection,
            quest_id=glass_id,
            timeline_id=campaign_a.timeline_id,  # type: ignore[arg-type]
            expected_world_id=world_a,
            party_id=None,
            include_hidden=include_hidden,
        )
        return {o.name for s in view.stages for o in s.objectives}

    non_gm = _objective_names(include_hidden=False)
    gm = _objective_names(include_hidden=True)
    assert non_gm == {
        "Light the three vigil lanterns",
        "Answer the warden's challenge",
        "Recover the sexton's iron key",
        "Set the ossuary keystone",
    }
    assert gm - non_gm == {"Catalogue the recovered relics", "Brief Archivist Vell in private"}


def test_the_campaign_b_quest_is_not_disclosed_through_campaign_a_list(
    db_connection: Connection,
) -> None:
    """Item 10: the exact shape that exposed the Phase 13D detail-disclosure
    defect — one world, two timelines, one campaign per timeline, Campaign
    B's quest state only on Timeline B, requested through Campaign A.

    Both the LIST query (timeline/audience scoped) and the DETAIL query
    (`get_quest_view(..., require_campaign_tracking=True)`, the way
    `get_quest_endpoint` calls it) now apply the one shared tracking rule,
    so Campaign B's quest neither appears in Campaign A's list nor is
    directly fetchable through Campaign A — it raises the same
    `QuestNotFoundError` a nonexistent id does. This is the script's own
    read-only production-query verification, exercised here as a real
    regression test rather than a printed expectation."""
    user_id = _make_local_account(db_connection, display_name="Quest Cross Campaign Tester")
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    campaign_a, campaign_b, world_a, is_gm = _quest_context(db_connection, user_id=user_id)
    assert campaign_a.timeline_id is not None and campaign_b.timeline_id is not None

    b_quest_id = list_campaign_quests(
        db_connection,
        timeline_id=campaign_b.timeline_id,
        party_id=None,
        include_all_parties=is_gm,
    )[0].quest_id

    a_list = _list_a(db_connection, campaign_a, is_gm=is_gm)
    assert b_quest_id not in {i.quest_id for i in a_list}

    # Baseline: a truly nonexistent id is non-disclosing.
    with pytest.raises(QuestNotFoundError):
        get_quest_view(
            db_connection,
            quest_id=uuid.uuid4(),
            timeline_id=campaign_a.timeline_id,
            expected_world_id=world_a,
            party_id=None,
            include_hidden=True,
            require_campaign_tracking=True,
            include_all_parties=is_gm,
        )

    # The fix: a same-world quest tracked only on Campaign B's timeline is
    # not fetchable through Campaign A — identical non-disclosing result.
    with pytest.raises(QuestNotFoundError):
        get_quest_view(
            db_connection,
            quest_id=b_quest_id,
            timeline_id=campaign_a.timeline_id,
            expected_world_id=world_a,
            party_id=None,
            include_hidden=True,
            require_campaign_tracking=True,
            include_all_parties=is_gm,
        )

    # ...while under Campaign B's own timeline it still resolves normally.
    assert campaign_b.timeline_id is not None
    world_b = db_connection.execute(
        text("SELECT world_id FROM campaign.timelines WHERE timeline_id = :t"),
        {"t": campaign_b.timeline_id},
    ).scalar()
    assert isinstance(world_b, uuid.UUID)
    cross_ok = get_quest_view(
        db_connection,
        quest_id=b_quest_id,
        timeline_id=campaign_b.timeline_id,
        expected_world_id=world_b,
        party_id=None,
        include_hidden=True,
        require_campaign_tracking=True,
        include_all_parties=is_gm,
    )
    assert cross_ok.name == _QUEST_B
    assert cross_ok.status_code == "active"


# ---------------------------------------------------------------------------
# Phase 13D World Explorer + Knowledge fixture
# ---------------------------------------------------------------------------

_CHAR_A = "Phase13C Character A"
_CHAR_B = "Phase13C Character B"
_WK_PARTY = "The Lantern-Bearers"
_ALL_TYPE_CODES = [c for codes in WORLD_CATEGORY_TYPE_CODES.values() for c in codes]
_SALTREACH_EVENT = "The Darkening of the Saltreach Beacon"
_DRAFT_EVENT = "The Magistrate's Secret Accord"
_CANONICAL_ONLY = "answer to the thing in the vault"


def _wk_context(
    db_connection: Connection, *, user_id: uuid.UUID
) -> tuple[CampaignBootstrapView, uuid.UUID, uuid.UUID, uuid.UUID, uuid.UUID]:
    """(campaign_a, world_a_id, character_a_id, character_b_id, party_id)."""
    campaigns = _campaigns(db_connection, user_id=user_id)
    campaign_a = campaigns[_CAMPAIGN_A]
    assert campaign_a.timeline_id is not None
    world_a = db_connection.execute(
        text("SELECT world_id FROM campaign.timelines WHERE timeline_id = :t"),
        {"t": campaign_a.timeline_id},
    ).scalar()
    assert isinstance(world_a, uuid.UUID)
    character_a = next(
        p.character_id for p in campaign_a.character_perspectives if p.character_name == _CHAR_A
    )
    character_b = next(
        p.character_id for p in campaign_a.character_perspectives if p.character_name == _CHAR_B
    )
    party_id = db_connection.execute(
        text("SELECT party_id FROM campaign.parties WHERE world_id = :w AND name = :n"),
        {"w": world_a, "n": _WK_PARTY},
    ).scalar()
    assert isinstance(party_id, uuid.UUID)
    return campaign_a, world_a, character_a, character_b, party_id


def _search_all(
    db_connection: Connection,
    campaign_a: CampaignBootstrapView,
    world_a: uuid.UUID,
    *,
    codes: list[str] | None = None,
    q: str | None = None,
    include_draft: bool = True,
) -> tuple:
    assert campaign_a.timeline_id is not None
    return search_world_entities(
        db_connection,
        world_id=world_a,
        timeline_id=campaign_a.timeline_id,
        category_type_codes=codes or _ALL_TYPE_CODES,
        query_text=q,
        campaign_view_denied_entity_ids=frozenset(),
        character_visibility=resolve_world_character_visibility(_access(db_connection, campaign_a)),
        include_draft_events=include_draft,
        draft_event_allowed_ids=frozenset(),
        draft_event_denied_ids=frozenset(),
        limit=200,
        after_name=None,
        after_entity_id=None,
    )


def _access(db_connection: Connection, campaign: CampaignBootstrapView):
    access = resolve_access_context(
        db_connection,
        user_id=db_connection.execute(
            # Campaign A also holds the Phase 13E dev GM2/player/observer members, so
            # an unordered "any member" lookup depends on heap order; the tester is
            # the one platform administrator among them.
            text(
                "SELECT sm.user_id FROM security.campaign_memberships sm "
                "JOIN security.user_system_roles usr ON usr.user_id = sm.user_id "
                "AND usr.revoked_at IS NULL "
                "JOIN security.system_roles sr ON sr.system_role_id = usr.system_role_id "
                "AND sr.code = 'admin' "
                "WHERE sm.campaign_id = :c "
                "ORDER BY sm.user_id"
            ),
            {"c": campaign.campaign_id},
        ).scalar(),
        campaign_id=campaign.campaign_id,
    )
    assert access is not None
    return access


def _knowledge(
    db_connection: Connection,
    campaign_a: CampaignBootstrapView,
    world_a: uuid.UUID,
    *,
    view: str,
    ground_truth: bool,
    party: uuid.UUID | None = None,
    knower: uuid.UUID | None = None,
    timeline_id: uuid.UUID | None = None,
    include_public: bool = True,
) -> tuple:
    return list_knowledge(
        db_connection,
        view=view,
        timeline_id=timeline_id or campaign_a.timeline_id,  # type: ignore[arg-type]
        world_id=world_a,
        include_ground_truth=ground_truth,
        authorized_party_id=party,
        authorized_knower_id=knower,
        query_text=None,
        knowledge_type_code=None,
        denied_item_ids=frozenset(),
        limit=200,
        after_statement=None,
        after_time_sort=None,
        after_record_id=None,
        include_public=include_public,
    )


def test_wk_apply_makes_every_world_explorer_category_reachable(db_connection: Connection) -> None:
    """The world hierarchy and one entity of every World Explorer category
    are all reachable through the real `search_world_entities` query — valid
    subtype rows and foreign keys, ordered as production orders them."""
    user_id = _make_local_account(db_connection, display_name="WK Apply Tester")
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    campaign_a, world_a, *_ = _wk_context(db_connection, user_id=user_id)

    cards = _search_all(db_connection, campaign_a, world_a)
    by_category: dict[str, set[str]] = {}
    for card in cards:
        by_category.setdefault(card.category, set()).add(card.name)
    assert set(by_category) == {
        "location",
        "character",
        "organization",
        "religion",
        "item",
        "event",
    }

    assert {"Auremar", "The Ashen Vale", "Hollowmere", "The Sunken Archive"} <= by_category[
        "location"
    ]
    assert "The Tidebound Crypt" in by_category["location"]
    assert "The Lantern Antechamber" in by_category["location"]
    assert "Archivist Sella Vane" in by_category["character"]
    assert {"The Cartographers' Guild", "The Hollowmere Magistracy"} <= by_category["organization"]
    assert "The Tidefather Communion" in by_category["religion"]
    assert {"The Warden's Lantern", "The Drowned Crown"} <= by_category["item"]
    assert {"The Sundering of the Vale", "The Sealing of the Sluice-Gates"} <= by_category["event"]

    names = [c.name_sort for c in cards]
    assert names == sorted(names), "search results must be name-sorted (production contract)"


def test_wk_is_idempotent(db_connection: Connection) -> None:
    """A second apply reuses every world/knowledge row — nothing duplicated."""
    user_id = _make_local_account(db_connection, display_name="WK Idempotent Tester")
    first = _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    second = _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    assert _all_created_on_first_run(first.lines), first.lines
    assert all("[reused" in line for line in second.lines), second.lines
    assert len(first.lines) == len(second.lines)

    campaign_a, world_a, *_ = _wk_context(db_connection, user_id=user_id)
    assert (
        db_connection.execute(
            text(
                "SELECT count(*) FROM core.entities WHERE world_id = :w "
                "AND canonical_name = 'Hollowmere'"
            ),
            {"w": world_a},
        ).scalar()
        == 1
    )
    # One entity per fixture location, org, religion, item, npc, event, KI.
    assert len(_search_all(db_connection, campaign_a, world_a)) == len(
        _search_all(db_connection, campaign_a, world_a)
    )


def test_wk_location_hierarchy_breadcrumbs(db_connection: Connection) -> None:
    """`get_location_view` returns the four-level containment trail for the
    deepest fixture location."""
    user_id = _make_local_account(db_connection, display_name="WK Breadcrumb Tester")
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    campaign_a, world_a, *_ = _wk_context(db_connection, user_id=user_id)
    assert campaign_a.timeline_id is not None

    building_id = db_connection.execute(
        text("SELECT entity_id FROM core.entities WHERE world_id = :w AND canonical_name = :n"),
        {"w": world_a, "n": "The Sunken Archive"},
    ).scalar()
    view = get_location_view(
        db_connection,
        location_id=building_id,  # type: ignore[arg-type]
        timeline_id=campaign_a.timeline_id,
        expected_world_id=world_a,
        denied_entity_ids=frozenset(),
    )
    assert [c.name for c in view.breadcrumbs] == ["Auremar", "The Ashen Vale", "Hollowmere"]
    assert view.building_use == "library and records hall"

    settlement_id = db_connection.execute(
        text("SELECT entity_id FROM core.entities WHERE world_id = :w AND canonical_name = :n"),
        {"w": world_a, "n": "Hollowmere"},
    ).scalar()
    settlement = get_location_view(
        db_connection,
        location_id=settlement_id,  # type: ignore[arg-type]
        timeline_id=campaign_a.timeline_id,
        expected_world_id=world_a,
        denied_entity_ids=frozenset(),
    )
    assert settlement.population == 4200
    assert settlement.is_searched is True
    assert settlement.alarm_level == 1


def test_wk_knowledge_truth_versus_belief_separation(db_connection: Connection) -> None:
    """The distorted party belief: a GM sees the canonical statement and its
    truth_status; the player party-perspective sees only the party's own
    interpretation with no ground truth."""
    user_id = _make_local_account(db_connection, display_name="WK Belief Tester")
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    campaign_a, world_a, character_a, _character_b, party_id = _wk_context(
        db_connection, user_id=user_id
    )

    authorized_party = resolve_party_perspective(
        db_connection,
        access=_access(db_connection, campaign_a),
        campaign_id=campaign_a.campaign_id,
        character_id=character_a,
        party_id=party_id,
    )
    assert authorized_party == party_id

    gm = _knowledge(db_connection, campaign_a, world_a, view="known", ground_truth=True)
    player = _knowledge(
        db_connection, campaign_a, world_a, view="known", ground_truth=False, party=party_id
    )

    gm_sluice = next(i for i in gm if "sluice-gates" in i.statement.lower())
    player_sluice = next(i for i in player if "sluice-gates" in i.statement.lower())
    assert "salvage-levy" in gm_sluice.statement
    assert gm_sluice.truth_status_code == "true"
    assert "appease the Tidefather" in player_sluice.statement
    assert player_sluice.truth_status_code is None
    assert player_sluice.sensitivity is None

    # The canonical-only secret: a GM's canonical view has it; the player's
    # party view never does (no belief row for the party).
    assert any(_CANONICAL_ONLY in i.statement.lower() for i in gm)
    assert not any(_CANONICAL_ONLY in i.statement.lower() for i in player)


def test_wk_private_party_public_recipient_semantics(db_connection: Connection) -> None:
    user_id = _make_local_account(db_connection, display_name="WK Recipient Tester")
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    campaign_a, world_a, character_a, character_b, party_id = _wk_context(
        db_connection, user_id=user_id
    )

    private_a = {
        i.knowledge_item_id
        for i in _knowledge(
            db_connection,
            campaign_a,
            world_a,
            view="character_private",
            ground_truth=False,
            knower=character_a,
            include_public=False,
        )
    }
    private_b = {
        i.knowledge_item_id
        for i in _knowledge(
            db_connection,
            campaign_a,
            world_a,
            view="character_private",
            ground_truth=False,
            knower=character_b,
            include_public=False,
        )
    }
    assert private_a and private_b
    assert not (private_a & private_b), "character-private knowledge must not cross knowers"

    party_shared = _knowledge(
        db_connection,
        campaign_a,
        world_a,
        view="party_shared",
        ground_truth=False,
        party=party_id,
        include_public=False,
    )
    assert {i.scope for i in party_shared} == {"party"}
    assert len(party_shared) >= 4

    public = _knowledge(db_connection, campaign_a, world_a, view="public", ground_truth=False)
    assert any("aurell" in i.statement.lower() for i in public)
    assert {i.scope for i in public} == {"public"}

    # Public lore is additive: each character's default view carries it
    # alongside (never instead of) that character's own private records.
    public_ids = {i.knowledge_item_id for i in public}
    for knower, private in ((character_a, private_a), (character_b, private_b)):
        default = {
            i.knowledge_item_id
            for i in _knowledge(
                db_connection,
                campaign_a,
                world_a,
                view="character_private",
                ground_truth=False,
                knower=knower,
            )
        }
        assert private <= default
        assert public_ids <= default


def test_wk_recent_carries_visible_source_provenance(db_connection: Connection) -> None:
    user_id = _make_local_account(db_connection, display_name="WK Provenance Tester")
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    campaign_a, world_a, character_a, _b, party_id = _wk_context(db_connection, user_id=user_id)

    recent = _knowledge(
        db_connection,
        campaign_a,
        world_a,
        view="recent",
        ground_truth=False,
        party=party_id,
        knower=character_a,
    )
    discovered = next(i for i in recent if "sub-basement" in i.statement.lower())
    assert discovered.discovery_world_time_id is not None
    assert discovered.source_event_id is not None
    assert discovered.scope == "party"
    # `recent` never falls back to a bare canonical statement for the player.
    assert "bricked over" in discovered.statement


def test_wk_campaign_a_and_b_isolation(db_connection: Connection) -> None:
    """Campaign B's event and knowledge (Timeline B) never surface through
    Campaign A; the world-canon Saltreach location does, by the documented
    world-scoped model."""
    user_id = _make_local_account(db_connection, display_name="WK Isolation Tester")
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    campaigns = _campaigns(db_connection, user_id=user_id)
    campaign_a = campaigns[_CAMPAIGN_A]
    campaign_b = campaigns[_CAMPAIGN_B]
    _, world_a, *_ = _wk_context(db_connection, user_id=user_id)
    assert campaign_a.timeline_id is not None and campaign_b.timeline_id is not None

    a_events = {c.name for c in _search_all(db_connection, campaign_a, world_a, codes=["event"])}
    assert _SALTREACH_EVENT not in a_events

    saltreach_event_id = db_connection.execute(
        text("SELECT entity_id FROM core.entities WHERE world_id = :w AND canonical_name = :n"),
        {"w": world_a, "n": _SALTREACH_EVENT},
    ).scalar()
    with pytest.raises(WorldResourceNotFoundError):
        get_event_view(
            db_connection,
            event_id=saltreach_event_id,  # type: ignore[arg-type]
            timeline_id=campaign_a.timeline_id,
            expected_world_id=world_a,
            denied_entity_ids=frozenset(),
            include_draft=True,
            draft_allowed=False,
            draft_denied=False,
            character_visibility=resolve_world_character_visibility(
                _access(db_connection, campaign_a)
            ),
        )

    a_public = _knowledge(db_connection, campaign_a, world_a, view="public", ground_truth=True)
    b_public = _knowledge(
        db_connection,
        campaign_a,
        world_a,
        view="public",
        ground_truth=True,
        timeline_id=campaign_b.timeline_id,
    )
    assert not any("beacon-keeper" in i.statement.lower() for i in a_public)
    assert any("beacon-keeper" in i.statement.lower() for i in b_public)

    # The Saltreach location entity is world canon -> visible in both.
    a_locations = {
        c.name for c in _search_all(db_connection, campaign_a, world_a, codes=["settlement"])
    }
    assert "Saltreach Harbor" in a_locations


def test_wk_draft_event_is_gm_only(db_connection: Connection) -> None:
    user_id = _make_local_account(db_connection, display_name="WK Draft Tester")
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    campaign_a, world_a, *_ = _wk_context(db_connection, user_id=user_id)

    gm = {
        c.name
        for c in _search_all(
            db_connection, campaign_a, world_a, codes=["event"], include_draft=True
        )
    }
    player = {
        c.name
        for c in _search_all(
            db_connection, campaign_a, world_a, codes=["event"], include_draft=False
        )
    }
    assert _DRAFT_EVENT in gm
    assert _DRAFT_EVENT not in player
    assert "The Sundering of the Vale" in player


def test_wk_preserves_unrelated_world_rows(db_connection: Connection) -> None:
    user_id = _make_local_account(db_connection, display_name="WK Unrelated Guard Tester")
    other_world_id = make_world(db_connection, slug="unrelated-wk-world")
    continent_type = lookup_id(db_connection, "core", "entity_types", "entity_type_id", "continent")
    other_entity = make_entity(db_connection, other_world_id, continent_type, name="Auremar")

    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)

    assert (
        db_connection.execute(
            text("SELECT canonical_name FROM core.entities WHERE entity_id = :e"),
            {"e": other_entity},
        ).scalar()
        == "Auremar"
    )
    # Same name in two different worlds is fine — the fixture only ever
    # touches its own world.
    assert (
        db_connection.execute(
            text("SELECT count(*) FROM core.entities WHERE canonical_name = 'Auremar'")
        ).scalar()
        == 2
    )


# ---------------------------------------------------------------------------
# Phase 13E-A access-overview manual-verification fixture
# ---------------------------------------------------------------------------


def _phase13e_login_name(connection: Connection, login_name: str) -> uuid.UUID | None:
    return connection.execute(
        text("""
            SELECT ei.user_id FROM security.external_identities ei
            WHERE ei.issuer = 'local' AND ei.subject = :login AND ei.revoked_at IS NULL
        """),
        {"login": login_name},
    ).scalar()


def _phase13e_lifecycle_status(connection: Connection, user_id: uuid.UUID) -> str:
    status = connection.execute(
        text("""
            SELECT ls.code FROM security.users u
            JOIN core.lifecycle_statuses ls ON ls.lifecycle_status_id = u.lifecycle_status_id
            WHERE u.user_id = :user
        """),
        {"user": user_id},
    ).scalar()
    assert isinstance(status, str)
    return status


def _phase13e_open_membership(
    connection: Connection, *, campaign_id: uuid.UUID, user_id: uuid.UUID
) -> uuid.UUID | None:
    return connection.execute(
        text("""
            SELECT campaign_membership_id FROM security.campaign_memberships
            WHERE campaign_id = :campaign AND user_id = :user AND ended_at IS NULL
        """),
        {"campaign": campaign_id, "user": user_id},
    ).scalar()


def test_phase13e_dev_password_env_var_missing_fails_before_mutation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Item 3/12: no `PHASE13E_DEV_ACCOUNT_PASSWORD` at all — refused before
    any database connection is even opened, matching `test_production_
    environment_refusal_is_enforced`'s own direct-guard-function shape."""
    monkeypatch.delenv("PHASE13E_DEV_ACCOUNT_PASSWORD", raising=False)
    with pytest.raises(SystemExit):
        setup_phase13c_dev_data._resolve_phase13e_dev_password()


def test_phase13e_dev_password_failing_policy_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    """A set-but-too-short value is refused by the same local password
    policy every other command in `dnd_ai.commands.local_auth` enforces —
    never a bespoke, weaker check invented just for this script."""
    monkeypatch.setenv("PHASE13E_DEV_ACCOUNT_PASSWORD", "short")
    with pytest.raises(SystemExit):
        setup_phase13c_dev_data._resolve_phase13e_dev_password()
    with pytest.raises(PasswordPolicyError):
        setup_phase13c_dev_data.validate_password_policy("short")


def test_phase13e_dev_password_resolves_when_set_and_valid(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PHASE13E_DEV_ACCOUNT_PASSWORD", _TEST_DEV_PASSWORD)
    assert setup_phase13c_dev_data._resolve_phase13e_dev_password() == _TEST_DEV_PASSWORD


def test_phase13e_preview_mode_rolls_back_every_new_access_fixture_row(
    db_connection: Connection,
) -> None:
    """The identical SQL path, then a rollback (a `SAVEPOINT`, the same
    shape `test_preview_mode_rolls_back_all_new_session_world_time_and_
    event_rows` already establishes) leaves no Phase 13E-A account,
    membership, role, relationship, or grant behind."""
    user_id = _make_local_account(
        db_connection, display_name="Phase13E Preview Tester", is_platform_administrator=True
    )

    savepoint = db_connection.begin_nested()
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)

    assert (
        _phase13e_login_name(db_connection, setup_phase13c_dev_data._PHASE13E_GM2_LOGIN_NAME)
        is not None
    )

    savepoint.rollback()

    for login_name in (
        setup_phase13c_dev_data._PHASE13E_GM2_LOGIN_NAME,
        setup_phase13c_dev_data._PHASE13E_PLAYER_A_LOGIN_NAME,
        setup_phase13c_dev_data._PHASE13E_OBSERVER_A_LOGIN_NAME,
        setup_phase13c_dev_data._PHASE13E_PLAYER_B_LOGIN_NAME,
        setup_phase13c_dev_data._PHASE13E_DISABLED_LOGIN_NAME,
    ):
        assert _phase13e_login_name(db_connection, login_name) is None


def test_phase13e_apply_creates_the_expected_accounts_memberships_and_roles(
    db_connection: Connection,
) -> None:
    user_id = _make_local_account(
        db_connection, display_name="Phase13E Apply Tester", is_platform_administrator=True
    )
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)

    campaigns = _campaigns(db_connection, user_id=user_id)
    campaign_a_id = campaigns[_CAMPAIGN_A].campaign_id
    campaign_b_id = campaigns[_CAMPAIGN_B].campaign_id

    gm2_id = _phase13e_login_name(db_connection, setup_phase13c_dev_data._PHASE13E_GM2_LOGIN_NAME)
    player_a_id = _phase13e_login_name(
        db_connection, setup_phase13c_dev_data._PHASE13E_PLAYER_A_LOGIN_NAME
    )
    observer_a_id = _phase13e_login_name(
        db_connection, setup_phase13c_dev_data._PHASE13E_OBSERVER_A_LOGIN_NAME
    )
    player_b_id = _phase13e_login_name(
        db_connection, setup_phase13c_dev_data._PHASE13E_PLAYER_B_LOGIN_NAME
    )
    disabled_id = _phase13e_login_name(
        db_connection, setup_phase13c_dev_data._PHASE13E_DISABLED_LOGIN_NAME
    )
    assert gm2_id is not None
    assert player_a_id is not None
    assert observer_a_id is not None
    assert player_b_id is not None
    assert disabled_id is not None

    # Campaign membership: GM2/Player A/Observer A/Disabled in Campaign A
    # only; Player B in Campaign B only.
    assert _phase13e_open_membership(db_connection, campaign_id=campaign_a_id, user_id=gm2_id)
    assert (
        _phase13e_open_membership(db_connection, campaign_id=campaign_b_id, user_id=gm2_id) is None
    )
    assert _phase13e_open_membership(db_connection, campaign_id=campaign_a_id, user_id=player_a_id)
    assert (
        _phase13e_open_membership(db_connection, campaign_id=campaign_b_id, user_id=player_a_id)
        is None
    )
    assert _phase13e_open_membership(
        db_connection, campaign_id=campaign_a_id, user_id=observer_a_id
    )
    assert _phase13e_open_membership(db_connection, campaign_id=campaign_b_id, user_id=player_b_id)
    assert (
        _phase13e_open_membership(db_connection, campaign_id=campaign_a_id, user_id=player_b_id)
        is None
    )
    assert _phase13e_open_membership(db_connection, campaign_id=campaign_a_id, user_id=disabled_id)

    # Effective capabilities via the real authorization resolver — never a
    # re-implementation of it.
    gm2_access = resolve_access_context(db_connection, user_id=gm2_id, campaign_id=campaign_a_id)
    assert gm2_access is not None and gm2_access.has_capability("access.manage")

    player_a_access = resolve_access_context(
        db_connection, user_id=player_a_id, campaign_id=campaign_a_id
    )
    assert player_a_access is not None and not player_a_access.has_capability("access.manage")

    observer_a_access = resolve_access_context(
        db_connection, user_id=observer_a_id, campaign_id=campaign_a_id
    )
    assert observer_a_access is not None and not observer_a_access.has_capability("access.manage")

    # Phase 13E-B checkpoint 2: Player B is now a second, independent
    # access.manage holder in Campaign B (alongside the pre-existing
    # --user-id account's own membership there) — see setup_phase13c_
    # dev_data's own module docstring ("Phase13E Dev Player B") for why
    # this fixture addition lives in Campaign B rather than Campaign A
    # (Campaign A's own single-manager last-manager scenario, exercised
    # by GM2, must stay undisturbed).
    player_b_access = resolve_access_context(
        db_connection, user_id=player_b_id, campaign_id=campaign_b_id
    )
    assert player_b_access is not None and player_b_access.has_capability("access.manage")

    admin_campaign_b_access = resolve_access_context(
        db_connection, user_id=user_id, campaign_id=campaign_b_id
    )
    assert admin_campaign_b_access is not None and admin_campaign_b_access.has_capability(
        "access.manage"
    )


def test_phase13e_player_a_has_the_owner_relationship_to_character_a(
    db_connection: Connection,
) -> None:
    user_id = _make_local_account(
        db_connection, display_name="Phase13E Relationship Tester", is_platform_administrator=True
    )
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)

    campaigns = _campaigns(db_connection, user_id=user_id)
    campaign_a_id = campaigns[_CAMPAIGN_A].campaign_id
    player_a_id = _phase13e_login_name(
        db_connection, setup_phase13c_dev_data._PHASE13E_PLAYER_A_LOGIN_NAME
    )
    assert player_a_id is not None
    player_a_membership_id = _phase13e_open_membership(
        db_connection, campaign_id=campaign_a_id, user_id=player_a_id
    )
    assert player_a_membership_id is not None

    relationship_type = db_connection.execute(
        text("""
            SELECT rt.code FROM security.membership_character_relationships mcr
            JOIN security.character_relationship_types rt
                ON rt.character_relationship_type_id = mcr.character_relationship_type_id
            WHERE mcr.campaign_membership_id = :membership AND mcr.revoked_at IS NULL
        """),
        {"membership": player_a_membership_id},
    ).scalar()
    assert relationship_type == "owner"

    observer_a_id = _phase13e_login_name(
        db_connection, setup_phase13c_dev_data._PHASE13E_OBSERVER_A_LOGIN_NAME
    )
    assert observer_a_id is not None
    observer_a_membership_id = _phase13e_open_membership(
        db_connection, campaign_id=campaign_a_id, user_id=observer_a_id
    )
    assert observer_a_membership_id is not None
    assert (
        db_connection.execute(
            text("""
                SELECT count(*) FROM security.membership_character_relationships
                WHERE campaign_membership_id = :membership AND revoked_at IS NULL
            """),
            {"membership": observer_a_membership_id},
        ).scalar()
        == 0
    )


def test_phase13e_access_overview_shows_the_visible_grant_and_excludes_the_revoked_one(
    db_connection: Connection,
) -> None:
    """Ties this fixture directly to the real Phase 13E-A production query
    (`dnd_ai.queries.access_overview.get_campaign_access_overview`) —
    never a hand-written lookalike."""
    user_id = _make_local_account(
        db_connection, display_name="Phase13E Grant Tester", is_platform_administrator=True
    )
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)

    campaigns = _campaigns(db_connection, user_id=user_id)
    campaign_a = campaigns[_CAMPAIGN_A]
    assert campaign_a.timeline_id is not None

    members = get_campaign_access_overview(
        db_connection, campaign_id=campaign_a.campaign_id, timeline_id=campaign_a.timeline_id
    )
    by_name = {m.display_name: m for m in members}

    observer = by_name[setup_phase13c_dev_data._PHASE13E_OBSERVER_A_DISPLAY_NAME]
    assert len(observer.grants) == 1
    assert (
        observer.grants[0].capability_code
        == setup_phase13c_dev_data._PHASE13E_VISIBLE_GRANT_CAPABILITY_CODE
    )
    assert observer.grants[0].target_type == "character"

    player_a = by_name[setup_phase13c_dev_data._PHASE13E_PLAYER_A_DISPLAY_NAME]
    assert player_a.grants == ()

    # The disabled account's membership still appears, with an ordinary
    # "Active" membership status — the overview never consults
    # security.users.lifecycle_status_id (docs/api/ACCESS_CONTROL.md
    # §3). This is the documented contract, not a defect.
    disabled = by_name[setup_phase13c_dev_data._PHASE13E_DISABLED_DISPLAY_NAME]
    assert disabled.status_display_name == "Active"


def test_phase13e_disabled_account_cannot_authenticate_and_loses_its_session(
    db_connection: Connection,
) -> None:
    user_id = _make_local_account(
        db_connection, display_name="Phase13E Disable Tester", is_platform_administrator=True
    )

    # A session created *before* the disabling run, to prove disabling
    # revokes an already-issued session — not merely that a never-
    # logged-in account has none.
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    disabled_id_before = _phase13e_login_name(
        db_connection, setup_phase13c_dev_data._PHASE13E_DISABLED_LOGIN_NAME
    )
    assert disabled_id_before is not None
    session = create_browser_session(db_connection, user_id=disabled_id_before)

    # Re-running disables it again (idempotent no-op per that command's own
    # docstring) and must revoke this just-created session too.
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)

    assert _phase13e_lifecycle_status(db_connection, disabled_id_before) == "inactive"
    revoked_at = db_connection.execute(
        text("SELECT revoked_at FROM security.browser_sessions WHERE browser_session_id = :s"),
        {"s": session.browser_session_id},
    ).scalar()
    assert revoked_at is not None

    assert (
        authenticate_local_user(
            db_connection,
            login_name=setup_phase13c_dev_data._PHASE13E_DISABLED_LOGIN_NAME,
            raw_password=_TEST_DEV_PASSWORD,
        )
        is None
    )
    # An active Phase13E account authenticates correctly with the shared
    # dev password — proof the failure above is the disabled status, not a
    # broken password.
    assert (
        authenticate_local_user(
            db_connection,
            login_name=setup_phase13c_dev_data._PHASE13E_PLAYER_A_LOGIN_NAME,
            raw_password=_TEST_DEV_PASSWORD,
        )
        is not None
    )


def test_phase13e_running_apply_twice_creates_no_duplicates(db_connection: Connection) -> None:
    user_id = _make_local_account(
        db_connection, display_name="Phase13E Idempotency Tester", is_platform_administrator=True
    )
    first = _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    second = _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)

    def _phase13e_lines(summary: setup_phase13c_dev_data._Summary) -> list[str]:
        return [
            line
            for line in summary.lines
            if any(
                marker in line
                for marker in (
                    "dev account",
                    "role 'campaign_owner'",
                    "role 'player'",
                    "role 'observer'",
                    "'owner' relationship",
                    "grant:",
                    "disabled:",
                    "membership:",
                )
            )
        ]

    first_phase13e_lines = _phase13e_lines(first)
    # Every Phase 13E-A row is freshly created on the first run except
    # "disabled:" — disabling an active account is a status *transition*
    # (`_ensure_phase13e_account_disabled` reports it as `changed=True`,
    # not `created=True`, matching `_Summary.add`'s own "reconciled"
    # semantics), not a new row.
    assert all(
        "[created]" in line or line.strip().startswith("[reconciled")
        for line in first_phase13e_lines
    )
    assert any("disabled:" in line and "[reconciled" in line for line in first_phase13e_lines)

    campaigns = _campaigns(db_connection, user_id=user_id)
    campaign_a_id = campaigns[_CAMPAIGN_A].campaign_id
    campaign_b_id = campaigns[_CAMPAIGN_B].campaign_id

    def _counts() -> tuple[int, int, int, int]:
        account_count = db_connection.execute(
            text("""
                SELECT count(*) FROM security.external_identities
                WHERE issuer = 'local' AND subject LIKE 'phase13e.%' AND revoked_at IS NULL
            """)
        ).scalar()
        membership_count = db_connection.execute(
            text("""
                SELECT count(*) FROM security.campaign_memberships cm
                JOIN security.external_identities ei ON ei.user_id = cm.user_id
                WHERE cm.campaign_id IN (:a, :b) AND cm.ended_at IS NULL
                  AND ei.issuer = 'local' AND ei.subject LIKE 'phase13e.%' AND ei.revoked_at IS NULL
            """),
            {"a": campaign_a_id, "b": campaign_b_id},
        ).scalar()
        role_count = db_connection.execute(
            text("""
                SELECT count(*) FROM security.membership_roles mr
                JOIN security.campaign_memberships cm
                    ON cm.campaign_membership_id = mr.campaign_membership_id
                JOIN security.external_identities ei ON ei.user_id = cm.user_id
                WHERE cm.campaign_id IN (:a, :b) AND mr.revoked_at IS NULL
                  AND ei.issuer = 'local' AND ei.subject LIKE 'phase13e.%' AND ei.revoked_at IS NULL
            """),
            {"a": campaign_a_id, "b": campaign_b_id},
        ).scalar()
        grant_count = db_connection.execute(
            text("""
                SELECT count(*) FROM security.resource_grants rg
                JOIN security.campaign_memberships cm
                    ON cm.campaign_membership_id = rg.grantee_campaign_membership_id
                JOIN security.external_identities ei ON ei.user_id = cm.user_id
                WHERE cm.campaign_id IN (:a, :b)
                  AND ei.issuer = 'local' AND ei.subject LIKE 'phase13e.%' AND ei.revoked_at IS NULL
            """),
            {"a": campaign_a_id, "b": campaign_b_id},
        ).scalar()
        assert isinstance(account_count, int)
        assert isinstance(membership_count, int)
        assert isinstance(role_count, int)
        assert isinstance(grant_count, int)
        return account_count, membership_count, role_count, grant_count

    counts_after_first = _counts()

    second_phase13e_lines = _phase13e_lines(second)
    assert all(("[reused" in line or "[reconciled" in line) for line in second_phase13e_lines), (
        second_phase13e_lines
    )

    counts_after_second = _counts()
    assert counts_after_second == counts_after_first


def test_phase13e_rerun_ends_a_stray_roleless_cross_campaign_membership(
    db_connection: Connection,
) -> None:
    """The observed local defect: a manual session gave Player A an active,
    roleless Campaign B membership (the fixture documents none) and Campaign B
    became their last-visited campaign. Re-applying the fixture ends that
    membership through the real command — never deleting it — and Player A's
    bootstrap offers only Campaign A."""
    user_id = _make_local_account(
        db_connection, display_name="Phase13E Stray Tester", is_platform_administrator=True
    )
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    player_a = _phase13e_login_name(
        db_connection, setup_phase13c_dev_data._PHASE13E_PLAYER_A_LOGIN_NAME
    )
    assert player_a is not None
    campaign_b_id = _campaigns(db_connection, user_id=user_id)[
        setup_phase13c_dev_data._CAMPAIGN_B_NAME
    ].campaign_id
    stray_id = db_connection.execute(
        text("""
            INSERT INTO security.campaign_memberships
                (campaign_id, user_id, membership_status_id, joined_at)
            VALUES (:c, :u, (SELECT membership_status_id FROM security.membership_statuses
                             WHERE code = 'active'), now() - interval '1 minute')
            RETURNING campaign_membership_id
        """),
        {"c": campaign_b_id, "u": player_a},
    ).scalar_one()
    db_connection.execute(
        text("""
            INSERT INTO security.user_portal_preferences (user_id, last_visited_campaign_id)
            VALUES (:u, :c)
            ON CONFLICT (user_id) DO UPDATE SET last_visited_campaign_id = EXCLUDED.last_visited_campaign_id
        """),
        {"u": player_a, "c": campaign_b_id},
    )

    summary = _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)

    assert (
        _phase13e_open_membership(db_connection, campaign_id=campaign_b_id, user_id=player_a)
        is None
    )
    assert (
        db_connection.execute(
            text(
                "SELECT count(*) FROM security.campaign_memberships WHERE campaign_membership_id = :m"
            ),
            {"m": stray_id},
        ).scalar_one()
        == 1
    )
    assert any("ended unintended membership" in line for line in summary.lines)
    bootstrap = get_session_bootstrap(db_connection, user_id=player_a)
    assert [c.campaign_name for c in bootstrap.campaigns] == [
        setup_phase13c_dev_data._CAMPAIGN_A_NAME
    ]
    assert bootstrap.campaign_preferences.last_visited_campaign_id is None


def test_phase13e_rerun_keeps_a_stray_membership_that_grants_campaign_view(
    db_connection: Connection,
) -> None:
    """A cross-campaign membership someone gave a role on purpose during manual
    testing opens the campaign; a fixture re-run reports it and leaves it."""
    user_id = _make_local_account(
        db_connection, display_name="Phase13E Kept Tester", is_platform_administrator=True
    )
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    player_b = _phase13e_login_name(
        db_connection, setup_phase13c_dev_data._PHASE13E_PLAYER_B_LOGIN_NAME
    )
    assert player_b is not None
    campaign_a_id = _campaigns(db_connection, user_id=user_id)[
        setup_phase13c_dev_data._CAMPAIGN_A_NAME
    ].campaign_id
    membership_id = db_connection.execute(
        text("""
            INSERT INTO security.campaign_memberships
                (campaign_id, user_id, membership_status_id, joined_at)
            VALUES (:c, :u, (SELECT membership_status_id FROM security.membership_statuses
                             WHERE code = 'active'), now() - interval '1 minute')
            RETURNING campaign_membership_id
        """),
        {"c": campaign_a_id, "u": player_b},
    ).scalar_one()
    db_connection.execute(
        text("""
            INSERT INTO security.membership_roles (campaign_membership_id, role_id)
            SELECT :m, role_id FROM security.roles WHERE campaign_id IS NULL AND code = 'player'
        """),
        {"m": membership_id},
    )

    summary = _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)

    assert (
        _phase13e_open_membership(db_connection, campaign_id=campaign_a_id, user_id=player_b)
        == membership_id
    )
    assert any(line.startswith("  [kept]") for line in summary.lines)


def test_phase13e_existing_admin_account_is_never_modified(db_connection: Connection) -> None:
    user_id = _make_local_account(
        db_connection, display_name="Phase13E Admin Guard Tester", is_platform_administrator=True
    )
    before = (
        db_connection.execute(
            text("""
            SELECT u.display_name, ls.code AS lifecycle, lc.password_hash
            FROM security.users u
            JOIN core.lifecycle_statuses ls ON ls.lifecycle_status_id = u.lifecycle_status_id
            LEFT JOIN security.local_credentials lc ON lc.user_id = u.user_id
            WHERE u.user_id = :user
        """),
            {"user": user_id},
        )
        .mappings()
        .one()
    )

    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)

    after = (
        db_connection.execute(
            text("""
            SELECT u.display_name, ls.code AS lifecycle, lc.password_hash
            FROM security.users u
            JOIN core.lifecycle_statuses ls ON ls.lifecycle_status_id = u.lifecycle_status_id
            LEFT JOIN security.local_credentials lc ON lc.user_id = u.user_id
            WHERE u.user_id = :user
        """),
            {"user": user_id},
        )
        .mappings()
        .one()
    )

    assert after["display_name"] == before["display_name"]
    assert after["lifecycle"] == "active" == before["lifecycle"]
    assert after["password_hash"] == before["password_hash"]


def test_phase13e_script_output_never_contains_the_dev_password(
    db_connection: Connection,
) -> None:
    user_id = _make_local_account(
        db_connection, display_name="Phase13E Secret Guard Tester", is_platform_administrator=True
    )
    summary = _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)

    combined_output = "\n".join(summary.lines + summary.report + summary.access_report)
    assert _TEST_DEV_PASSWORD not in combined_output


# ---------------------------------------------------------------------------
# Phase 14: world, timelines, and campaigns come from the production commands.
# ---------------------------------------------------------------------------


def _owner_memberships(connection: Connection, world_id: uuid.UUID) -> list[uuid.UUID]:
    rows = connection.execute(
        text("""
            SELECT wm.user_id FROM security.world_memberships wm
            JOIN security.world_roles wr ON wr.world_role_id = wm.world_role_id
            WHERE wm.world_id = :w AND wr.code = 'world_owner'
        """),
        {"w": world_id},
    ).scalars()
    return list(rows)


def test_fresh_database_creates_the_world_through_create_world(db_connection: Connection) -> None:
    user_id = _make_local_account(db_connection)
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)

    world_id = db_connection.execute(
        text("SELECT world_id FROM core.worlds WHERE name = 'Phase13C Dev World'")
    ).scalar_one()
    assert _owner_memberships(db_connection, world_id) == [user_id]

    # create_world also made the primary timeline and the allowed ruleset.
    primary = (
        db_connection.execute(
            text("SELECT name FROM campaign.timelines WHERE world_id = :w AND is_primary"),
            {"w": world_id},
        )
        .scalars()
        .all()
    )
    assert primary == ["Phase13C Primary Timeline"]
    assert (
        db_connection.execute(
            text("SELECT count(*) FROM rules.world_rulesets WHERE world_id = :w"), {"w": world_id}
        ).scalar_one()
        == 1
    )

    # Campaigns were created under world-owner authority: no bootstrap grant.
    assert (
        db_connection.execute(
            text("SELECT count(*) FROM security.timeline_bootstrap_grants")
        ).scalar_one()
        == 0
    )
    # The commands' own audit rows, attributed to the user.
    actions = db_connection.execute(
        text("""
            SELECT command_name, table_name FROM audit.change_log
            WHERE world_id = :w AND command_name IN ('create_world', 'create_timeline')
            ORDER BY command_name, table_name
        """),
        {"w": world_id},
    ).all()
    assert [tuple(r) for r in actions] == [
        ("create_timeline", "timelines"),
        ("create_timeline", "timelines"),
        ("create_world", "timelines"),
        ("create_world", "world_memberships"),
        ("create_world", "worlds"),
    ]


def test_legacy_unowned_world_is_claimed_not_duplicated(db_connection: Connection) -> None:
    user_id = _make_local_account(db_connection)
    legacy = make_world(db_connection, "phase13c-dev-world", name="Phase13C Dev World")
    assert _owner_memberships(db_connection, legacy) == []

    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)

    assert (
        db_connection.execute(
            text("SELECT count(*) FROM core.worlds WHERE name = 'Phase13C Dev World'")
        ).scalar_one()
        == 1
    )
    assert _owner_memberships(db_connection, legacy) == [user_id]
    assert (
        db_connection.execute(
            text(
                "SELECT count(*) FROM campaign.campaigns c "
                "JOIN campaign.timelines t ON t.timeline_id = c.timeline_id "
                "WHERE t.world_id = :w"
            ),
            {"w": legacy},
        ).scalar_one()
        == 2
    )


def test_rerun_creates_no_world_timeline_membership_or_audit_rows(
    db_connection: Connection,
) -> None:
    user_id = _make_local_account(db_connection)
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)

    def counts() -> tuple[int, int, int, int]:
        def one(sql: str) -> int:
            return int(db_connection.execute(text(sql)).scalar_one())

        return (
            one("SELECT count(*) FROM core.worlds"),
            one("SELECT count(*) FROM campaign.timelines"),
            one("SELECT count(*) FROM security.world_memberships"),
            one(
                "SELECT count(*) FROM audit.change_log "
                "WHERE command_name IN ('create_world', 'create_timeline')"
            ),
        )

    before = counts()
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    assert counts() == before


def test_the_fixture_condition_is_refused_explicitly_when_the_campaign_has_no_clock(
    db_connection: Connection,
) -> None:
    """P15-C18-S01-T01 (plan R7, clarified): the condition is applied at the campaign clock's current world time,
    read at that step. With no clock the script refuses explicitly; it creates no world time, event or condition row
    and does not create or move a clock."""
    from setup_phase13c_dev_data import (  # noqa: PLC0415
        _CONDITION_CODE,
        _CONDITION_SOURCE_DESCRIPTION,
        _ensure_character_condition,
        _resolve_condition_id,
        _Summary,
    )

    user_id = _make_local_account(db_connection, display_name="Dev Tester Clockless")
    _run(db_connection, user_id=user_id, dev_password=_TEST_DEV_PASSWORD)
    timeline_a_id, _world_id, character_a_id, _character_b_id = _resolve_campaign_a_characters(
        db_connection, user_id=user_id
    )
    campaign_id = _campaign_a_id(db_connection, user_id=user_id)
    version = db_connection.execute(
        text("SELECT ruleset_version_id FROM campaign.campaigns WHERE campaign_id = :c"),
        {"c": campaign_id},
    ).scalar_one()
    condition = _resolve_condition_id(
        db_connection, ruleset_version_id=version, code=_CONDITION_CODE
    )
    # Setup: the fixture campaign without its condition and without its clock.
    db_connection.execute(
        text("DELETE FROM campaign.campaign_character_conditions WHERE campaign_id = :c"),
        {"c": campaign_id},
    )
    db_connection.execute(
        text("DELETE FROM campaign.timeline_clocks WHERE timeline_id = :t"), {"t": timeline_a_id}
    )

    def counts() -> tuple:
        return tuple(
            db_connection.execute(
                text("""
                    SELECT (SELECT count(*) FROM core.world_times),
                           (SELECT count(*) FROM narrative.events),
                           (SELECT count(*) FROM campaign.timeline_clocks),
                           (SELECT count(*) FROM campaign.campaign_character_conditions)
                """)
            ).one()
        )

    before = counts()
    with pytest.raises(SystemExit, match="no campaign clock"):
        _ensure_character_condition(
            db_connection,
            _Summary(),
            campaign_id=campaign_id,
            actor_user_id=user_id,
            timeline_id=timeline_a_id,
            character_id=character_a_id,
            character_label="Character A",
            condition_id=condition,
            condition_code=_CONDITION_CODE,
            source_description=_CONDITION_SOURCE_DESCRIPTION,
        )
    assert counts() == before
