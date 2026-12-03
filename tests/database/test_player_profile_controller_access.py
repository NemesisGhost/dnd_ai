# ruff: noqa: F811 - the imported fixtures are used by parameter name
"""A live controller reads the campaign player profile (P15-C12-S01-T01, plan sections 2.2 and 4, A4-A8).

ADR 0021 section 2.5: a live, in-effect control assignment of the character confers `character.view_player_profile`
through the code-only matrix, independent of `canon.edit`. Every case runs over real HTTP on both GET routes. The
assignments are real rows (`tests/factories.py::make_control_assignment`); revocation and replacement go through the
real C11 routes. A refusal is the generic 404 a caller gets for a character with no profile, byte for byte, and no
profile marker reaches a refused caller, an audit row, a receipt or a log.
"""

import json
import logging
import uuid
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from dnd_ai.domain.player_profiles import PLAYER_PROFILE_FIELDS
from tests.database.test_campaign_owner_gate import (  # noqa: F401 - fixtures used by name
    Gate,
    client_factory,
    g,
)
from tests.database.test_character_public_profile_restrictions import npc  # noqa: F401
from tests.database.test_control_assignment_commands import (  # noqa: F401 - fixtures used by name
    Env,
    Person,
    _person,
    _tidy,
    env,
    post,
    replace_body,
    replace_path,
    revoke_path,
    seed,
)
from tests.database.test_player_profile_api import _text_of_tables
from tests.database.test_player_profile_provenance_restrictions import (  # noqa: F401 - fixtures used by name
    copy_in,
    source,
)
from tests.database.test_r01_s2_profile_routes import (  # noqa: F401 - fixtures used by name
    pooled,
    pooled_factory,
)
from tests.database.test_r01_s3_authoring_routes import (  # noqa: F401 - fixtures used by name
    World,
    code,
    w,
)
from tests.database.test_r01_s5e2_membership_routes import (  # noqa: F401 - fixtures used by name
    Scene,
    m,
    pooled2,
    pooled2_factory,
    s,
)
from tests.factories import (
    lookup_id,
    make_campaign,
    make_campaign_membership,
    make_control_assignment,
    make_membership_character_relationship,
    make_membership_role,
    make_resource_grant,
    make_timeline_clock,
    make_user,
    make_world_time,
    relationship_type_id,
)
from tests.player_profile_support import markers, seed_player_profile

pytestmark = pytest.mark.database

Factory = Callable[[uuid.UUID], TestClient]
SUFFIXES = ("", "/versions/1")


@pytest.fixture(autouse=True)
def _tidy_profiles(env: Env, s: Scene) -> Iterator[None]:
    """The profiles seeded here are committed, and tests elsewhere count the whole profile tables."""
    yield
    with s.w.engine.begin() as cleanup:
        cleanup.execute(text("SET LOCAL session_replication_role = replica"))
        for table in ("character_player_profile_versions", "character_player_profiles"):
            cleanup.execute(
                text(
                    f"DELETE FROM campaign.{table} WHERE campaign_id IN "  # noqa: S608
                    "(SELECT campaign_id FROM campaign.campaigns WHERE timeline_id = :t)"
                ),
                {"t": env.timeline_id},
            )


def url(campaign: uuid.UUID, character: uuid.UUID, suffix: str = "") -> str:
    return f"/campaigns/{campaign}/characters/{character}/player-profile{suffix}"


def fetch(factory: Factory, user: uuid.UUID, path: str) -> Any:
    with factory(user) as client:
        return client.get(path)


def fixed(response: Any) -> dict[str, Any]:
    """A response body without the per-request correlation id, so two refusals compare byte for byte."""
    data = response.json()
    if isinstance(data.get("error"), dict):
        data["error"].pop("correlation_id", None)
    return dict(data)


def seed_profile(s: Scene, env: Env, character: uuid.UUID) -> dict[str, str]:
    fields = markers("A")
    seed_player_profile(
        s.w.engine,
        campaign_id=s.w.campaign_id,
        character_id=character,
        editor_membership_id=env.owner.membership,
        fields=fields,
    )
    return fields


def assert_reads(
    factory: Factory,
    s: Scene,
    character: uuid.UUID,
    person: Person,
    *,
    status: int,
    reference: dict[str, Any],
    fields: dict[str, str],
    label: str,
) -> None:
    """Both routes give `status`; a 404 is the generic body and carries no marker, a 200 equals the GM's."""
    for suffix in SUFFIXES:
        response = fetch(factory, person.user, url(s.w.campaign_id, character, suffix))
        assert response.status_code == status, (label, suffix, response.text)
        if status == 404:
            assert fixed(response) == reference, (label, suffix)
            for marker in fields.values():
                assert marker not in response.text, (label, suffix, marker)


def gm_view(
    factory: Factory, s: Scene, env: Env, character: uuid.UUID
) -> dict[str, dict[str, Any]]:
    views = {}
    for suffix in SUFFIXES:
        response = fetch(factory, env.owner.user, url(s.w.campaign_id, character, suffix))
        assert response.status_code == 200, response.text
        views[suffix] = response.json()
    return views


def generic_404(factory: Factory, s: Scene, env: Env) -> dict[str, Any]:
    """What a non-reader gets for a character that has no profile at all."""
    response = fetch(factory, env.player.user, url(s.w.campaign_id, env.character2))
    assert response.status_code == 404, response.text
    return fixed(response)


# --- A4: the read rows of plan section 2.2 -------------------------------------------------------------------


def test_a_live_controller_reads_both_routes_exactly_as_the_gm_does_and_everyone_else_gets_the_generic_404(
    s: Scene, env: Env, pooled_factory: Factory
) -> None:
    """Role-independent: a primary and a co-controller from a player role, and a co-controller from the observer role
    (`campaign.view` only), read both routes with the GM's exact response. A controller of another character, a legacy
    relationship holder, a player and a non-member are refused with the generic 404."""
    fields = seed_profile(s, env, env.character)
    seed(s, env.p1, env.character, "primary_controller", "ongoing")
    seed(s, env.p2, env.character, "co_controller", "ongoing")
    seed(s, env.observer, env.character, "co_controller", "ongoing")
    with s.w.engine.begin() as c:
        elsewhere = _person(c, s, "Controls J", s.player)
        legacy = _person(c, s, "Legacy", s.player)
        make_membership_character_relationship(
            c,
            legacy.membership,
            env.character,
            relationship_type_id(c, "primary_controller"),
            timeline_id=env.timeline_id,
        )
        outsider = Person(make_user(c, "No membership"), uuid.uuid4())
    seed(s, elsewhere, env.character2, "primary_controller", "ongoing")

    expected = gm_view(pooled_factory, s, env, env.character)
    assert set(expected[""]) == {"character_id", "character_active", "profile", "fields_catalog"}
    assert expected[""]["profile"]["fields"] == fields
    for label, person in (("primary", env.p1), ("co", env.p2), ("observer co", env.observer)):
        for suffix in SUFFIXES:
            response = fetch(
                pooled_factory, person.user, url(s.w.campaign_id, env.character, suffix)
            )
            assert response.status_code == 200, (label, suffix, response.text)
            assert response.json() == expected[suffix], (label, suffix)

    reference = generic_404(pooled_factory, s, env)
    for label, person in (
        ("controller of another character", elsewhere),
        ("legacy relationship row", legacy),
        ("player without an assignment", env.player),
        ("no membership", outsider),
    ):
        assert_reads(
            pooled_factory,
            s,
            env.character,
            person,
            status=404,
            reference=reference,
            fields=fields,
            label=label,
        )


def test_a_dated_assignment_reads_only_while_the_campaign_clock_places_it_in_effect(
    s: Scene, env: Env, pooled_factory: Factory
) -> None:
    """Live: the clock inside the window. Undetermined (no clock), upcoming and ended: refused. An ongoing assignment
    needs no clock."""
    fields = seed_profile(s, env, env.character)
    with s.w.engine.begin() as c:
        t = [make_world_time(c, s.w.world_id, key) for key in (10, 20, 30, 40, 50)]
        live, ended, upcoming = (
            _person(c, s, label, s.player) for label in ("Live", "Ended", "Up")
        )
    seed(s, env.p1, env.character, "primary_controller", "ongoing")
    seed(s, live, env.character, "co_controller", "dated", from_time=t[1], to_time=t[3])
    seed(s, ended, env.character, "co_controller", "dated", from_time=t[0], to_time=t[1])
    seed(s, upcoming, env.character, "co_controller", "dated", from_time=t[3], to_time=t[4])
    reference = generic_404(pooled_factory, s, env)

    def check(expected: dict[str, int], phase: str) -> None:
        people = {"ongoing": env.p1, "live": live, "ended": ended, "upcoming": upcoming}
        for name, status in expected.items():
            assert_reads(
                pooled_factory,
                s,
                env.character,
                people[name],
                status=status,
                reference=reference,
                fields=fields,
                label=f"{phase}: {name}",
            )

    check({"ongoing": 200, "live": 404, "ended": 404, "upcoming": 404}, "no campaign clock")
    with s.w.engine.begin() as c:
        make_timeline_clock(c, env.timeline_id, t[2])
    check({"ongoing": 200, "live": 200, "ended": 404, "upcoming": 404}, "clock at 30")


def test_a_whole_character_deny_removes_the_controller_branch_but_a_canon_edit_deny_does_not(
    s: Scene, env: Env, pooled_factory: Factory
) -> None:
    fields = seed_profile(s, env, env.character)
    seed(s, env.p1, env.character, "primary_controller", "ongoing")
    seed(s, env.p2, env.character, "co_controller", "ongoing")
    reference = generic_404(pooled_factory, s, env)
    with s.w.engine.begin() as c:
        for person, capability in ((env.p1, "campaign.view"), (env.p2, "canon.edit")):
            make_resource_grant(
                c,
                s.w.campaign_id,
                lookup_id(c, "security", "capabilities", "capability_id", capability),
                timeline_id=env.timeline_id,
                grantee_campaign_membership_id=person.membership,
                effect="deny",
                entity_id=env.character,
            )
    assert_reads(
        pooled_factory,
        s,
        env.character,
        env.p1,
        status=404,
        reference=reference,
        fields=fields,
        label="whole-character deny",
    )
    assert_reads(
        pooled_factory,
        s,
        env.character,
        env.p2,
        status=200,
        reference=reference,
        fields=fields,
        label="canon.edit deny only",
    )


# --- A5: campaign isolation ---------------------------------------------------------------------------------


def test_control_of_the_same_character_in_two_campaigns_reads_only_that_campaigns_profile(
    s: Scene, env: Env, pooled_factory: Factory
) -> None:
    fields_a = seed_profile(s, env, env.character)
    with s.w.engine.begin() as c:
        other_campaign = make_campaign(c, env.timeline_id, "Second campaign")
        other_owner = make_campaign_membership(c, other_campaign, make_user(c, "Owner B"))
        make_membership_role(c, other_owner, s.owner)
        in_b = make_campaign_membership(c, other_campaign, env.p1.user)
        make_membership_role(c, in_b, s.player)
        make_control_assignment(
            c,
            in_b,
            env.character,
            "primary_controller",
            "ongoing",
            campaign_id=other_campaign,
        )
    seed(s, env.p1, env.character, "primary_controller", "ongoing")
    fields_b = markers("B")
    seed_player_profile(
        s.w.engine,
        campaign_id=other_campaign,
        character_id=env.character,
        editor_membership_id=other_owner,
        fields=fields_b,
    )
    for campaign, own, foreign in (
        (s.w.campaign_id, fields_a, fields_b),
        (other_campaign, fields_b, fields_a),
    ):
        response = fetch(pooled_factory, env.p1.user, url(campaign, env.character))
        assert response.status_code == 200, response.text
        assert response.json()["profile"]["fields"] == own
        assert not any(marker in response.text for marker in foreign.values())


# --- A6: revocation and replacement through the real C11 routes ---------------------------------------------------


def test_revocation_and_replacement_end_the_read_for_the_old_controller_only(
    s: Scene, env: Env, pooled_factory: Factory
) -> None:
    fields = seed_profile(s, env, env.character)
    primary = seed(s, env.p1, env.character, "primary_controller", "ongoing")
    co = seed(s, env.p2, env.character, "co_controller", "ongoing")
    reference = generic_404(pooled_factory, s, env)

    def check(person: Person, status: int, label: str) -> None:
        assert_reads(
            pooled_factory,
            s,
            env.character,
            person,
            status=status,
            reference=reference,
            fields=fields,
            label=label,
        )

    check(env.p1, 200, "primary before")
    check(env.p2, 200, "co before")
    revoked = post(pooled_factory, env.owner.user, revoke_path(s, co), {"reason": "stepping back"})
    assert code(revoked) == 200, revoked.text
    check(env.p2, 404, "revoked co-controller")
    check(env.p1, 200, "primary unaffected by a co-controller revocation")
    replaced = post(
        pooled_factory, s.w.gm_user, replace_path(s, env.character), replace_body(env.p3)
    )
    assert code(replaced) == 201, replaced.text
    assert replaced.json()["revoked_control_assignment_id"] == str(primary)
    check(env.p1, 404, "replaced primary")
    check(env.p3, 200, "new primary")


# --- A8: a controller's read writes and discloses nothing ----------------------------------------------------------


def test_a_controllers_read_writes_no_audit_row_or_receipt_and_logs_no_profile_text(
    s: Scene,
    env: Env,
    pooled_factory: Factory,
    caplog: pytest.LogCaptureFixture,
) -> None:
    fields = seed_profile(s, env, env.character)
    seed(s, env.p1, env.character, "primary_controller", "ongoing")
    engine = s.w.engine

    def footprint() -> tuple[str, str]:
        return (
            _text_of_tables(engine, "audit", world=s.w.world_id),
            _text_of_tables(engine, "%idempot%"),
        )

    before = footprint()
    caplog.set_level(logging.DEBUG)
    bodies = []
    for suffix in SUFFIXES:
        response = fetch(pooled_factory, env.p1.user, url(s.w.campaign_id, env.character, suffix))
        assert response.status_code == 200, response.text
        bodies.append(response.text)
    after = footprint()
    assert after == before
    assert set(json.loads(bodies[0])["profile"]["fields"]) == set(PLAYER_PROFILE_FIELDS)
    swept = "\n".join(
        [*after, *(f"{record.name} {record.getMessage()}" for record in caplog.records)]
    )
    for marker in fields.values():
        assert marker not in swept, marker
