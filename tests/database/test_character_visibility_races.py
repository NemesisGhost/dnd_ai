# ruff: noqa: F811 - the imported fixtures are used by parameter name
"""P15-C13-S02-T03 correction F-3, C-3: player-character visibility is decided by the statement that discloses it.

Before the correction a request computed the hidden ids (`lifecycle_hidden_entity_ids`) in one statement and read
cards, counts or the detail in later ones, so a change committed in between was not seen. These controlled races (the
R01 S3 world `w`, its guarded pool and the statement gate, no sleeps) pause each path immediately before its content
statement, commit a change, and release:

- a delegation revoked before the search, count or detail content statement: no draft card, no count, no detail, no id;
- a submitted originated draft returned to its origin's draft before the search statement: another campaign's world
  reviewer no longer gets its card (the origin authority of `decide_player_character_action`);
- controls: unchanged authority returns the card; a first publication committed before the statement leaves the card
  visible (now published);
- a revocation committed after the detail's disclosing statement does not retract the response.
"""

import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import Engine, text

from tests.database.test_character_private_read_races import (  # noqa: F401 - fixtures used by name
    Scene,
    _delegate,
    _paused,
    _player_character,
    _revoke,
    s,
)
from tests.database.test_r01_s2_profile_routes import (  # noqa: F401 - fixtures used by name
    pooled,
    pooled_factory,
    wait_lapsed,
)
from tests.database.test_r01_s3_authoring_routes import (  # noqa: F401 - fixture used by name
    Factory,
    World,
    code,
    w,
)
from tests.factories import make_campaign, make_campaign_membership, make_membership_role
from tests.http_race_support import StatementGate, run_in_thread

pytestmark = pytest.mark.database

#: The search page's content statement (`search_world_entities`), the counts' (`count_world_entities`) and the character
#: detail's identity statement (`get_character_view`), the same text before and after the correction.
_SEARCH_CONTENT = r"AS shown_summary"
_COUNT_CONTENT = r"count\(\*\) AS total"
_DETAIL_CONTENT = r"c\.size_category, et\.code AS entity_type_code"
#: A statement the character detail runs after its disclosing statement (the eligibility flags' facts).
_AFTER_DETAIL = r"SELECT cs\.code AS canon_status, o\.origin_campaign_id"


def _get(factory: Factory, user: uuid.UUID, path: str) -> Any:
    with factory(user) as client:
        return client.get(path)


def _search(w: World, factory: Factory, user: uuid.UUID, name: str) -> Any:
    return _get(factory, user, f"{w.base}/world/search?include_noncanon=true&q={name}")


def _counts(w: World, factory: Factory, user: uuid.UUID, name: str) -> Any:
    return _get(factory, user, f"{w.base}/world/search/counts?include_noncanon=true&q={name}")


def _character_count(response: Any) -> int:
    assert code(response) == 200, response.text
    return int(response.json()["counts"]["character"])


def _set_status(w: World, character: uuid.UUID, status: str) -> None:
    with w.engine.begin() as connection:
        connection.execute(
            text("""
                UPDATE core.entities SET canon_status_id =
                    (SELECT canon_status_id FROM core.canon_statuses WHERE code = :s)
                WHERE entity_id = :c
            """),
            {"c": character, "s": status},
        )


@pytest.fixture
def draft(w: World, s: Scene) -> uuid.UUID:
    """A steward's never-published player character (no origin) delegated to the campaign: the delegate sees its card."""
    return _player_character(w, "Veiled Draft", canon="draft")


def test_c3_a_revocation_before_the_search_statement_withholds_the_draft_card(
    w: World, s: Scene, draft: uuid.UUID, pooled: Engine, pooled_factory: Factory
) -> None:
    delegation = _delegate(w, draft)
    assert str(draft) in _search(w, pooled_factory, s.delegate, "Veiled").text  # visible before
    response = _paused(
        pooled,
        _SEARCH_CONTENT,
        lambda: _search(w, pooled_factory, s.delegate, "Veiled"),
        lambda: _revoke(w, delegation),
    )
    assert code(response) == 200, response.text
    assert str(draft) not in response.text and "Veiled Draft" not in response.text


def test_c3_a_revocation_before_the_count_statement_withholds_the_count(
    w: World, s: Scene, draft: uuid.UUID, pooled: Engine, pooled_factory: Factory
) -> None:
    delegation = _delegate(w, draft)
    assert _character_count(_counts(w, pooled_factory, s.delegate, "Veiled")) == 1
    response = _paused(
        pooled,
        _COUNT_CONTENT,
        lambda: _counts(w, pooled_factory, s.delegate, "Veiled"),
        lambda: _revoke(w, delegation),
    )
    assert _character_count(response) == 0


def test_c3_a_revocation_before_the_detail_content_refuses_the_detail(
    w: World, s: Scene, draft: uuid.UUID, pooled: Engine, pooled_factory: Factory
) -> None:
    delegation = _delegate(w, draft)
    path = f"{w.base}/characters/{draft}"
    assert code(_get(pooled_factory, s.delegate, path)) == 200
    response = _paused(
        pooled,
        _DETAIL_CONTENT,
        lambda: _get(pooled_factory, s.delegate, path),
        lambda: _revoke(w, delegation),
    )
    assert code(response) == 404, response.text
    assert "Veiled Draft" not in response.text


def test_c3_unchanged_authority_keeps_the_card_count_and_detail(
    w: World, s: Scene, draft: uuid.UUID, pooled: Engine, pooled_factory: Factory
) -> None:
    _delegate(w, draft)

    def unrelated() -> None:
        with w.engine.begin() as connection:
            connection.execute(text("SELECT 1"))

    card = _paused(
        pooled, _SEARCH_CONTENT, lambda: _search(w, pooled_factory, s.delegate, "Veiled"), unrelated
    )
    assert str(draft) in card.text
    count = _paused(
        pooled, _COUNT_CONTENT, lambda: _counts(w, pooled_factory, s.delegate, "Veiled"), unrelated
    )
    assert _character_count(count) == 1
    detail = _paused(
        pooled,
        _DETAIL_CONTENT,
        lambda: _get(pooled_factory, s.delegate, f"{w.base}/characters/{draft}"),
        unrelated,
    )
    assert code(detail) == 200 and detail.json()["name"] == "Veiled Draft"


def test_c3_a_revocation_after_the_detail_disclosure_does_not_retract_it(
    w: World, s: Scene, draft: uuid.UUID, pooled: Engine, pooled_factory: Factory
) -> None:
    delegation = _delegate(w, draft)
    response = _paused(
        pooled,
        _AFTER_DETAIL,
        lambda: _get(pooled_factory, s.delegate, f"{w.base}/characters/{draft}"),
        lambda: _revoke(w, delegation),
    )
    assert code(response) == 200, response.text
    assert response.json()["name"] == "Veiled Draft"


@pytest.fixture
def other_origin(w: World) -> Iterator[uuid.UUID]:
    """A submitted player character originated in a second campaign of the world. The S3 world's GM (a world reviewer,
    `canon.edit` in the first campaign) sees it as another campaign's steward while it is submitted."""
    with w.engine.begin() as connection:
        timeline = connection.execute(
            text("SELECT timeline_id FROM campaign.campaigns WHERE campaign_id = :c"),
            {"c": w.campaign_id},
        ).scalar_one()
        second = make_campaign(connection, timeline, "Second Campaign")
        # every active campaign keeps an access manager (checked at commit): the world's GM owns it
        owner_role = connection.execute(
            text(
                "SELECT role_id FROM security.roles WHERE code = 'campaign_owner' AND campaign_id IS NULL"
            )
        ).scalar_one()
        make_membership_role(
            connection, make_campaign_membership(connection, second, w.gm_user), owner_role
        )
    character = _player_character(w, "Origin Pending", canon="proposed")
    with w.engine.begin() as connection:
        connection.execute(
            text("""
                INSERT INTO character.character_authoring_origins
                    (character_id, origin_campaign_id, created_by_user_id)
                VALUES (:c, :a, :u)
            """),
            {"c": character, "a": second, "u": w.gm_user},
        )
    yield character


def test_c3_a_return_to_draft_before_the_search_statement_withholds_another_origins_card(
    w: World, other_origin: uuid.UUID, pooled: Engine, pooled_factory: Factory
) -> None:
    assert str(other_origin) in _search(w, pooled_factory, w.gm_user, "Origin").text
    response = _paused(
        pooled,
        _SEARCH_CONTENT,
        lambda: _search(w, pooled_factory, w.gm_user, "Origin"),
        lambda: _set_status(w, other_origin, "draft"),
    )
    assert code(response) == 200, response.text
    assert str(other_origin) not in response.text


def test_c3_a_first_publication_before_the_search_statement_keeps_the_card_visible(
    w: World, other_origin: uuid.UUID, pooled: Engine, pooled_factory: Factory
) -> None:
    """Control: the first publication ends the origin rights, and the published character is visible to the reader."""
    response = _paused(
        pooled,
        _SEARCH_CONTENT,
        lambda: _search(w, pooled_factory, w.gm_user, "Origin"),
        lambda: _set_status(w, other_origin, "canon"),
    )
    assert code(response) == 200, response.text
    assert str(other_origin) in response.text


# --- correction F-3, D-5: expiry judged at the disclosing statement ------------------------------------------------------


def _delegate_role(w: World, user: uuid.UUID) -> uuid.UUID:
    with w.engine.connect() as connection:
        return uuid.UUID(
            str(
                connection.execute(
                    text("""
                        SELECT mr.membership_role_id
                        FROM security.membership_roles mr
                        JOIN security.campaign_memberships cm
                          ON cm.campaign_membership_id = mr.campaign_membership_id
                        WHERE cm.campaign_id = :c AND cm.user_id = :u AND mr.revoked_at IS NULL
                    """),
                    {"c": w.campaign_id, "u": user},
                ).scalar_one()
            )
        )


def _expiring_during_pause(
    w: World,
    pooled: Engine,
    pattern: str,
    request: Any,
    role: uuid.UUID,
    *,
    lapse: bool,
) -> Any:
    """Luna's ordering: the request's transaction begins while the campaign role is live; the request pauses before
    the disclosing statement (`pattern`); the role's expiry is set to that transaction's start plus one second, so every
    earlier statement judged it live; when `lapse`, the test waits until the database clock has passed it, then
    releases. The control (`lapse` false) sets the expiry an hour later and releases at once."""
    with StatementGate(pooled, pattern) as gate:
        worker = run_in_thread("expiring-read", request)
        gate.wait_reached()
        with w.engine.begin() as connection:
            connection.execute(text("SET LOCAL lock_timeout = '5s'"))
            moved = connection.execute(
                text("""
                    UPDATE security.membership_roles
                    SET expires_at = (SELECT xact_start FROM pg_stat_activity WHERE pid = :pid)
                                     + CAST(:after AS interval)
                    WHERE membership_role_id = :r AND revoked_at IS NULL
                """),
                {"pid": gate.pid, "r": role, "after": "1 second" if lapse else "1 hour"},
            ).rowcount
            assert moved == 1
        if lapse:
            wait_lapsed(w.engine, role)
        gate.release()
        return worker.wait("the paused read finishes")


@pytest.mark.parametrize("lapse", (True, False), ids=("expired", "control"))
def test_d5_a_role_expiring_before_the_search_statement_withholds_the_delegated_card(
    lapse: bool, w: World, s: Scene, draft: uuid.UUID, pooled: Engine, pooled_factory: Factory
) -> None:
    _delegate(w, draft)
    response = _expiring_during_pause(
        w,
        pooled,
        _SEARCH_CONTENT,
        lambda: _search(w, pooled_factory, s.delegate, "Veiled"),
        _delegate_role(w, s.delegate),
        lapse=lapse,
    )
    assert code(response) == 200, response.text
    assert (str(draft) in response.text) is not lapse


@pytest.mark.parametrize("lapse", (True, False), ids=("expired", "control"))
def test_d5_a_role_expiring_before_the_count_statement_withholds_the_count(
    lapse: bool, w: World, s: Scene, draft: uuid.UUID, pooled: Engine, pooled_factory: Factory
) -> None:
    _delegate(w, draft)
    response = _expiring_during_pause(
        w,
        pooled,
        _COUNT_CONTENT,
        lambda: _counts(w, pooled_factory, s.delegate, "Veiled"),
        _delegate_role(w, s.delegate),
        lapse=lapse,
    )
    assert _character_count(response) == (0 if lapse else 1)


@pytest.mark.parametrize("lapse", (True, False), ids=("expired", "control"))
def test_d5_a_role_expiring_before_the_detail_final_gate_refuses_the_detail(
    lapse: bool, w: World, s: Scene, draft: uuid.UUID, pooled: Engine, pooled_factory: Factory
) -> None:
    """The detail's content is read after the pause and its final gated statement decides: an expired role refuses."""
    _delegate(w, draft)
    response = _expiring_during_pause(
        w,
        pooled,
        _DETAIL_CONTENT,
        lambda: _get(pooled_factory, s.delegate, f"{w.base}/characters/{draft}"),
        _delegate_role(w, s.delegate),
        lapse=lapse,
    )
    if lapse:
        assert code(response) == 404 and "Veiled Draft" not in response.text, response.text
    else:
        assert code(response) == 200 and response.json()["name"] == "Veiled Draft", response.text
