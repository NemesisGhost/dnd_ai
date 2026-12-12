"""knowledge-case: how the Knowledge list and detail behave for authors and everyone else today.

P15-C21 plan section 4 (K1-K14). This is a **characterization** record: every case asserts what the
campaign Knowledge list, the single-claim read and the cursor do at the C21 baseline
(`181d46d0`), before the publication filter exists. S01-T01 extends this file and updates only the
cases it intends to change (K12's cursor gap), each with a test-grading line.

Personas (one world, two campaigns on one timeline; section 4):
    A  world author: baseline campaign `canon.edit` + `world.canon.read_private`
    G  campaign-only GM: campaign `canon.edit`, no world role
    W  world private reader whose campaign role holds only `campaign.view`
    M  ordinary member and controller of a character in a party
    D  an author like A with targeted `campaign.view` denies on claims X and X2
    T  a member like M with a targeted `canon.edit` allow on the draft Y
    O  A's world role, GM of campaign B on the same world, a plain member of campaign A

The lists are read with `limit=100` unless a case is about paging.
"""

import base64
import json
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, Engine, text

from tests.database.test_api_knowledge_browse import Fixture, client_factory, f  # noqa: F401
from tests.factories import (
    lookup_id,
    make_campaign,
    make_campaign_membership,
    make_knowledge_item,
    make_location,
    make_membership_character_relationship,
    make_membership_role,
    make_resource_grant,
    make_role,
    make_role_capability,
    make_user,
    make_world_role_assignment,
    status_id,
)

pytestmark = pytest.mark.database


@dataclass
class Cast:
    """The personas, the claims and the ids the cases compare against."""

    a: uuid.UUID
    g: uuid.UUID
    w: uuid.UUID
    m: uuid.UUID
    d: uuid.UUID
    t: uuid.UUID
    o: uuid.UUID
    campaign_b_id: uuid.UUID
    extra_user_ids: list[uuid.UUID]
    # published
    canon: uuid.UUID
    x: uuid.UUID  # active canon, denied to D
    x2: uuid.UUID  # archived canon, denied to D
    superseded: uuid.UUID
    deprecated: uuid.UUID
    archived_canon: uuid.UUID
    # unpublished
    draft: uuid.UUID  # also Y, the claim T holds a targeted canon.edit allow on
    proposed: uuid.UUID
    approved: uuid.UUID
    rejected: uuid.UUID
    rumor_draft: uuid.UUID
    subject_draft: uuid.UUID  # its subject is an unpublished entity
    archived_draft: uuid.UUID
    archived_rejected: uuid.UUID
    deleted_draft: uuid.UUID
    subject_name: str

    @property
    def active_unpublished_known(self) -> set[uuid.UUID]:
        return {self.draft, self.proposed, self.approved, self.rejected, self.subject_draft}

    def published_active_known(self, fx: Fixture) -> set[uuid.UUID]:
        return {
            fx.fact_id,
            fx.private_id,
            fx.public_id,
            fx.other_party_only_id,
            self.canon,
            self.x,
            self.superseded,
            self.deprecated,
        }

    def canon_active_known(self, fx: Fixture) -> set[uuid.UUID]:
        return {
            fx.fact_id,
            fx.private_id,
            fx.public_id,
            fx.other_party_only_id,
            self.canon,
            self.x,
        }

    @property
    def never_listed_unpublished(self) -> set[uuid.UUID]:
        return {self.archived_draft, self.archived_rejected, self.deleted_draft}


def _claim(
    connection: Connection,
    fx: Fixture,
    statement: str,
    canon: str,
    lifecycle: str,
    *,
    kind: str = "fact",
    subject: uuid.UUID | None = None,
) -> uuid.UUID:
    item_id = make_knowledge_item(
        connection,
        fx.world_id,
        knowledge_type_code=kind,
        statement=statement,
        subject_entity_id=subject,
    )
    connection.execute(
        text(
            "UPDATE core.entities SET canon_status_id = :c, lifecycle_status_id = :l "
            "WHERE entity_id = :i"
        ),
        {
            "c": status_id(connection, "canon_statuses", canon),
            "l": status_id(connection, "lifecycle_statuses", lifecycle),
            "i": item_id,
        },
    )
    return item_id


def _member(
    connection: Connection,
    campaign_id: uuid.UUID,
    name: str,
    capabilities: tuple[str, ...],
) -> tuple[uuid.UUID, uuid.UUID]:
    user_id = make_user(connection, name)
    membership_id = make_campaign_membership(connection, campaign_id, user_id)
    role_id = make_role(connection, campaign_id=campaign_id, code=f"r_{uuid.uuid4().hex[:8]}")
    for code in capabilities:
        make_role_capability(
            connection,
            role_id,
            lookup_id(connection, "security", "capabilities", "capability_id", code),
        )
    make_membership_role(connection, membership_id, role_id)
    return user_id, membership_id


@pytest.fixture
def cast(postgres_engine: Engine, f: Fixture) -> Iterator[Cast]:  # noqa: F811
    with postgres_engine.begin() as connection:
        subject = make_location(connection, f.world_id, name="Hidden vault of Quenby")
        connection.execute(
            text("UPDATE core.entities SET canon_status_id = :c WHERE entity_id = :i"),
            {"c": status_id(connection, "canon_statuses", "draft"), "i": subject},
        )
        claims = {
            "canon": _claim(connection, f, "Canon claim zulu", "canon", "active"),
            "x": _claim(connection, f, "Claim xray canon", "canon", "active"),
            "x2": _claim(connection, f, "Claim xray archived", "canon", "archived"),
            "superseded": _claim(connection, f, "Claim superseded juliet", "superseded", "active"),
            "deprecated": _claim(connection, f, "Claim deprecated kilo", "deprecated", "active"),
            "archived_canon": _claim(connection, f, "Claim archived alpha", "canon", "archived"),
            "draft": _claim(connection, f, "Claim draft hotel", "draft", "active"),
            "proposed": _claim(connection, f, "Claim proposed lima", "proposed", "active"),
            "approved": _claim(connection, f, "Claim approved mike", "approved", "active"),
            "rejected": _claim(connection, f, "Claim rejected november", "rejected", "active"),
            "rumor_draft": _claim(
                connection, f, "Claim rumor draft oscar", "draft", "active", kind="rumor"
            ),
            "subject_draft": _claim(
                connection, f, "Claim draft about the vault", "draft", "active", subject=subject
            ),
            "archived_draft": _claim(
                connection, f, "Claim archived draft foxtrot", "draft", "archived"
            ),
            "archived_rejected": _claim(
                connection, f, "Claim archived rejected golf", "rejected", "archived"
            ),
            "deleted_draft": _claim(connection, f, "Claim deleted draft india", "draft", "deleted"),
        }

        view = "campaign.view"
        edit = "canon.edit"
        a, a_membership = _member(connection, f.campaign_id, "Author A", (view, edit))
        # A controls Aria too, so the (character, party) pair of K3 is an authorized one.
        make_membership_character_relationship(
            connection,
            a_membership,
            f.character_id,
            f.relationship_type_id,
            timeline_id=f.timeline_id,
        )
        make_world_role_assignment(connection, f.world_id, a, "world_editor")
        w, _ = _member(connection, f.campaign_id, "World reader W", (view,))
        make_world_role_assignment(connection, f.world_id, w, "world_editor")
        d, d_membership = _member(connection, f.campaign_id, "Author D", (view, edit))
        make_world_role_assignment(connection, f.world_id, d, "world_editor")
        t, t_membership = _member(connection, f.campaign_id, "Member T", (view,))
        o, _ = _member(connection, f.campaign_id, "Other GM O", (view,))
        make_world_role_assignment(connection, f.world_id, o, "world_editor")

        campaign_b = make_campaign(
            connection, f.timeline_id, name="Campaign B", lifecycle_status_code="pending"
        )
        o_b_membership = make_campaign_membership(connection, campaign_b, o)
        b_role = make_role(connection, campaign_id=campaign_b, code=f"b_{uuid.uuid4().hex[:8]}")
        for code in (view, edit):
            make_role_capability(
                connection,
                b_role,
                lookup_id(connection, "security", "capabilities", "capability_id", code),
            )
        make_membership_role(connection, o_b_membership, b_role)

        for target in (claims["x"], claims["x2"]):
            make_resource_grant(
                connection,
                f.campaign_id,
                f.view_capability_id,
                grantee_campaign_membership_id=d_membership,
                knowledge_item_id=target,
                effect="deny",
            )
        make_resource_grant(
            connection,
            f.campaign_id,
            f.canon_edit_capability_id,
            grantee_campaign_membership_id=t_membership,
            knowledge_item_id=claims["draft"],
        )

    built = Cast(
        a=a,
        g=f.gm_user_id,
        w=w,
        m=f.player_user_id,
        d=d,
        t=t,
        o=o,
        campaign_b_id=campaign_b,
        extra_user_ids=[a, w, d, t, o],
        subject_name="Hidden vault of Quenby",
        **claims,
    )
    yield built
    with postgres_engine.begin() as cleanup:
        cleanup.execute(text("SET LOCAL session_replication_role = replica"))
        for statement, params in (
            ("DELETE FROM security.world_memberships WHERE world_id = :w", {"w": f.world_id}),
            (
                "DELETE FROM security.membership_roles WHERE role_id IN "
                "(SELECT role_id FROM security.roles WHERE campaign_id = :c)",
                {"c": campaign_b},
            ),
            (
                "DELETE FROM security.role_capabilities WHERE role_id IN "
                "(SELECT role_id FROM security.roles WHERE campaign_id = :c)",
                {"c": campaign_b},
            ),
            ("DELETE FROM security.roles WHERE campaign_id = :c", {"c": campaign_b}),
            (
                "DELETE FROM security.campaign_memberships WHERE campaign_id = :c",
                {"c": campaign_b},
            ),
            ("DELETE FROM campaign.campaigns WHERE campaign_id = :c", {"c": campaign_b}),
        ):
            cleanup.execute(text(statement), params)
        # Campaign A's memberships, roles and grants are removed by the shared fixture; the extra
        # personas' own users go here, after their memberships are gone.
        cleanup.execute(
            text("DELETE FROM security.campaign_memberships WHERE user_id = ANY(:u)"),
            {"u": built.extra_user_ids},
        )
        cleanup.execute(
            text("DELETE FROM security.users WHERE user_id = ANY(:u)"),
            {"u": built.extra_user_ids},
        )


def _get(client: TestClient, fx: Fixture, **params: Any) -> Any:
    return client.get(f"/campaigns/{fx.campaign_id}/knowledge", params={"limit": 100, **params})


def _ids(response: Any) -> set[uuid.UUID]:
    assert response.status_code == 200, response.text
    return {uuid.UUID(item["knowledge_item_id"]) for item in response.json()["items"]}


def _client(factory: Callable[[uuid.UUID], TestClient], user_id: uuid.UUID) -> TestClient:
    return factory(user_id)


def _member_perspective(fx: Fixture) -> dict[str, str]:
    return {"character_id": str(fx.character_id), "party_id": str(fx.party_id)}


def _refusal(response: Any) -> dict[str, Any]:
    """The whole error body but the per-request correlation id, which is the only varying field."""
    body = response.json()
    assert set(body) == {"error"}
    error = {key: value for key, value in body["error"].items() if key != "correlation_id"}
    assert body["error"]["correlation_id"]
    return error


def _detail(client: TestClient, fx: Fixture, claim_id: uuid.UUID) -> Any:
    return client.get(f"/campaigns/{fx.campaign_id}/knowledge/{claim_id}")


def _pages(client: TestClient, fx: Fixture, limit: int, **params: Any) -> list[dict[str, Any]]:
    pages: list[dict[str, Any]] = []
    cursor: str | None = None
    for _ in range(50):
        query = dict(params, limit=limit)
        if cursor:
            query["cursor"] = cursor
        response = client.get(f"/campaigns/{fx.campaign_id}/knowledge", params=query)
        assert response.status_code == 200, response.text
        pages.append(response.json())
        cursor = response.json()["next_cursor"]
        if cursor is None:
            return pages
    raise AssertionError("pagination did not terminate")


def test_k1_author_known_active_lists_published_and_unpublished_with_state(
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
) -> None:
    response = _get(_client(client_factory, cast.a), f, view="known")
    assert _ids(response) == cast.published_active_known(f) | cast.active_unpublished_known
    body = response.json()
    assert body["archive_browse_available"] is True
    by_id = {item["knowledge_item_id"]: item for item in body["items"]}
    expected_state = {
        cast.draft: "draft",
        cast.proposed: "proposed",
        cast.approved: "approved",
        cast.rejected: "rejected",
        cast.subject_draft: "draft",
        cast.canon: "canon",
        cast.superseded: "superseded",
        cast.deprecated: "deprecated",
    }
    for claim_id, canon_status in expected_state.items():
        item = by_id[str(claim_id)]
        assert item["canon_status"] == canon_status
        assert item["lifecycle_status"] == "active"
    for item in body["items"]:
        assert item["canon_status"] is not None and item["lifecycle_status"] is not None
    # Drafts are mixed in with published claims, with nothing but the status to tell them apart.
    assert list(by_id).count(str(cast.draft)) == 1
    for hidden in cast.never_listed_unpublished | {cast.archived_canon, cast.x2}:
        assert str(hidden) not in by_id
    # The default and the explicit `active` are the same request.
    assert _ids(_get(_client(client_factory, cast.a), f, view="known", lifecycle="active")) == set(
        map(uuid.UUID, by_id)
    )


def test_k2_author_rumors_lists_the_rumor_draft_and_not_the_settled_drafts(
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
) -> None:
    ids = _ids(_get(_client(client_factory, cast.a), f, view="rumors"))
    assert cast.rumor_draft in ids
    assert not (ids & cast.active_unpublished_known)
    assert cast.rumor_draft not in _ids(_get(_client(client_factory, cast.a), f, view="known"))


def test_k3_an_authorized_party_pair_has_no_canonical_source_so_no_unpublished_claim(
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
) -> None:
    client = _client(client_factory, cast.a)
    for view in ("known", "rumors", "party_shared"):
        response = _get(client, f, view=view, **_member_perspective(f))
        assert response.status_code == 200, (view, response.text)
        ids = _ids(response)
        assert not (ids & (cast.active_unpublished_known | {cast.rumor_draft})), view
        assert f.fact_id in ids or view == "rumors"


def test_k4_author_archived_and_all_are_published_history_only(
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
) -> None:
    client = _client(client_factory, cast.a)
    archived = _ids(_get(client, f, view="known", lifecycle="archived"))
    assert archived == {cast.archived_canon, cast.x2}
    everything = _ids(_get(client, f, view="known", lifecycle="all"))
    assert everything == cast.published_active_known(f) | {cast.archived_canon, cast.x2}
    unpublished = cast.active_unpublished_known | cast.never_listed_unpublished | {cast.rumor_draft}
    assert not (everything & unpublished)
    assert not (archived & unpublished)


def test_k5_campaign_only_gm_sees_active_canon_and_is_refused_archive_browsing(
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
) -> None:
    client = _client(client_factory, cast.g)
    response = _get(client, f, view="known")
    assert _ids(response) == cast.canon_active_known(f)
    assert response.json()["archive_browse_available"] is False
    for lifecycle in ("archived", "all"):
        refused = _get(client, f, view="known", lifecycle=lifecycle)
        assert refused.status_code == 403
        assert refused.json()["error"]["code"] == "archive_browse_forbidden"
        assert str(cast.archived_canon) not in refused.text


def test_k6_world_reader_and_member_see_canon_through_audience_and_public_sources_only(
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
) -> None:
    for user_id, params, expected in (
        (cast.w, {}, {f.public_id}),
        (cast.m, _member_perspective(f), {f.fact_id, f.private_id, f.public_id}),
    ):
        client = _client(client_factory, user_id)
        response = _get(client, f, view="known", **params)
        assert _ids(response) == expected
        body = response.json()
        assert body["archive_browse_available"] is False
        for item in body["items"]:
            assert item["canon_status"] is None and item["lifecycle_status"] is None
        for lifecycle in ("archived", "all"):
            refused = _get(client, f, view="known", lifecycle=lifecycle, **params)
            assert refused.status_code == 403
            assert refused.json()["error"]["code"] == "archive_browse_forbidden"


def test_k7_a_targeted_view_deny_hides_the_claim_from_every_view_and_lifecycle(
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
) -> None:
    client = _client(client_factory, cast.d)
    for view in ("known", "rumors", "recent", "public"):
        for lifecycle in ("active", "archived", "all"):
            response = _get(client, f, view=view, lifecycle=lifecycle)
            assert response.status_code == 200, (view, lifecycle, response.text)
            assert cast.x not in _ids(response), (view, lifecycle)
    # The same author without the deny does list X (the deny is what removes it), and D still
    # lists everything else A does.
    assert cast.x in _ids(_get(_client(client_factory, cast.a), f, view="known"))
    assert _ids(_get(client, f, view="known")) == (
        cast.published_active_known(f) | cast.active_unpublished_known
    ) - {cast.x}
    missing = _detail(client, f, uuid.uuid4())
    assert missing.status_code == 404
    response = _detail(client, f, cast.x)
    assert response.status_code == 404
    assert _refusal(response) == _refusal(missing)


def test_k7_observation_a_deny_on_an_archived_claim_does_not_apply(
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
) -> None:
    """Beyond the plan's matrix, recorded so S01 does not read it as a regression: a targeted
    `campaign.view` deny is a resource grant, and a resource grant resolves only while its target is
    `active` (existing grant resolution; see the note in `test_api_knowledge_archive_browse`). D's
    deny on the *archived* canon claim X2 therefore changes nothing about archive browsing or the
    direct read. C21 does not touch this, and its plan's PA7 concerns the active claim X."""
    client = _client(client_factory, cast.d)
    assert cast.x2 in _ids(_get(client, f, view="known", lifecycle="archived"))
    assert cast.x2 in _ids(_get(client, f, view="known", lifecycle="all"))
    assert _detail(client, f, cast.x2).status_code == 200


def test_k8_a_targeted_canon_edit_allow_is_never_baseline(
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
) -> None:
    client = _client(client_factory, cast.t)
    for view in ("known", "rumors"):
        response = _get(client, f, view=view)
        assert cast.draft not in _ids(response)
        assert response.json()["archive_browse_available"] is False
    assert _ids(_get(client, f, view="known")) == {f.public_id}
    assert _get(client, f, view="known", lifecycle="archived").status_code == 403
    missing = _detail(client, f, uuid.uuid4())
    response = _detail(client, f, cast.draft)
    assert response.status_code == 404
    assert _refusal(response) == _refusal(missing)


def test_k9_a_gm_of_another_campaign_reads_this_one_as_a_member(
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
) -> None:
    client = _client(client_factory, cast.o)
    response = _get(client, f, view="known")
    assert _ids(response) == {f.public_id}
    assert response.json()["archive_browse_available"] is False
    assert _get(client, f, view="known", lifecycle="all").status_code == 403
    # In campaign B the same person is the GM (the persona is real, not just a role label).
    assert (
        client.get(
            f"/campaigns/{cast.campaign_b_id}/knowledge", params={"view": "known"}
        ).status_code
        == 200
    )


def test_k10_detail_opens_unpublished_claims_for_the_author_and_hides_them_from_others(
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
) -> None:
    author = _client(client_factory, cast.a)
    unpublished = cast.active_unpublished_known | {cast.rumor_draft}
    for claim_id in unpublished:
        response = _detail(author, f, claim_id)
        assert response.status_code == 200, (claim_id, response.text)
        assert response.json()["knowledge_item_id"] == str(claim_id)
    missing = _detail(author, f, uuid.uuid4())
    assert missing.status_code == 404
    for user_id in (cast.g, cast.w, cast.m):
        client = _client(client_factory, user_id)
        generic = _detail(client, f, uuid.uuid4())
        for claim_id in unpublished:
            response = _detail(client, f, claim_id)
            assert response.status_code == 404, (user_id, claim_id)
            assert _refusal(response) == _refusal(generic)


def test_k11_paging_returns_only_visible_rows_and_ends_exactly_once(
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
) -> None:
    client = _client(client_factory, cast.a)
    expected = cast.published_active_known(f) | cast.active_unpublished_known
    pages = _pages(client, f, limit=2, view="known")
    seen = [item["knowledge_item_id"] for page in pages for item in page["items"]]
    assert len(seen) == len(set(seen))
    assert {uuid.UUID(value) for value in seen} == expected
    for page in pages[:-1]:
        assert len(page["items"]) == 2 and page["next_cursor"] is not None
    assert pages[-1]["next_cursor"] is None and 1 <= len(pages[-1]["items"]) <= 2
    assert len(pages) == (len(expected) + 1) // 2
    # The same holds under a deny: the denied claim is never counted into a page.
    denied_pages = _pages(_client(client_factory, cast.d), f, limit=2, view="known")
    denied_seen = [item["knowledge_item_id"] for page in denied_pages for item in page["items"]]
    assert str(cast.x) not in denied_seen
    assert len(denied_seen) == len(expected) - 1
    for page in denied_pages[:-1]:
        assert len(page["items"]) == 2 and page["next_cursor"] is not None
    assert denied_pages[-1]["next_cursor"] is None


def _forged(keyset: str, values: list[object]) -> str:
    raw = json.dumps([1, keyset, values], separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def test_k12_cursor_identifies_the_whole_request_scope(
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
) -> None:
    """K12 as changed by S01-T01 (C21-R3). At the baseline an `active` cursor was accepted across a
    change of `q`, `type`, `include_public` or `view` (gap G3); each is now the 400 restart signal.
    Test grading: exposure 3 (every Knowledge list page), consequence 1 (no disclosure either way:
    every page re-authorizes), evidence 3 (the first direct check of cursor identity); it replaces
    the baseline assertions of acceptance, which are the intended change, and keeps the cases that
    did not change (lifecycle mismatch 400, malformed 422)."""
    client = _client(client_factory, cast.a)
    cursor = _get(client, f, view="known", limit=1).json()["next_cursor"]
    assert cursor
    mismatch = _get(client, f, view="known", lifecycle="archived", limit=1, cursor=cursor)
    assert mismatch.status_code == 400
    assert mismatch.json()["error"]["code"] == "cursor_filter_mismatch"
    garbage = _get(client, f, view="known", cursor="not-a-cursor")
    assert garbage.status_code == 422
    assert garbage.json()["error"]["code"] == "invalid_cursor"
    # Changed: rejected across a change of q, type, include_public and view.
    for changed in (
        {"q": "claim"},
        {"type": "fact"},
        {"include_public": False},
        {"view": "rumors"},
    ):
        query = {"view": "known", "limit": 1, "cursor": cursor, **changed}
        rejected = _get(client, f, **query)
        assert rejected.status_code == 400, changed
        assert rejected.json()["error"]["code"] == "cursor_filter_mismatch", changed
    # Unchanged: the same scope pages on.
    assert _get(client, f, view="known", limit=1, cursor=cursor).status_code == 200
    recent = _get(client, f, view="recent", limit=1).json()["next_cursor"]
    assert recent
    # Changed: a `recent` cursor is a Knowledge cursor of the other family -> 400 (was 422).
    crossed = _get(client, f, view="known", cursor=recent)
    assert crossed.status_code == 400
    assert crossed.json()["error"]["code"] == "cursor_filter_mismatch"
    foreign = _forged("knowledge_by_statement:all", ["a claim", str(uuid.uuid4())])
    assert _get(client, f, view="known", cursor=foreign).status_code == 400
    unknown = _forged("knowledge_by_something_else", ["a claim", str(uuid.uuid4())])
    assert _get(client, f, view="known", cursor=unknown).status_code == 422


def test_k13_an_unpublished_subject_is_summarized_for_the_author_and_unseen_by_the_gm(
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
) -> None:
    author_items = _get(_client(client_factory, cast.a), f, view="known").json()["items"]
    item = next(i for i in author_items if i["knowledge_item_id"] == str(cast.subject_draft))
    assert item["subject"] is not None and item["subject"]["name"] == cast.subject_name
    assert item["subject_entity_id"] == item["subject"]["entity_id"]
    gm = _get(_client(client_factory, cast.g), f, view="known")
    assert cast.subject_draft not in _ids(gm)
    assert cast.subject_name not in gm.text


_WRITE_COUNTS = (
    "SELECT (SELECT count(*) FROM audit.change_log) AS audit, "
    "(SELECT count(*) FROM security.idempotent_requests) AS idem, "
    "(SELECT count(*) FROM security.actor_idempotent_requests) AS actor_idem, "
    "(SELECT count(*) FROM narrative.events) AS events, "
    "(SELECT count(*) FROM knowledge.knowledge_items) AS claims, "
    "(SELECT count(*) FROM core.entities) AS entities, "
    "(SELECT count(*) FROM security.resource_grants) AS grants, "
    "(SELECT count(*) FROM campaign.party_knowledge) AS party_knowledge, "
    "(SELECT count(*) FROM knowledge.public_knowledge) AS public_knowledge"
)


def test_k14_lists_and_details_write_nothing(
    postgres_engine: Engine,
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
) -> None:
    def counts() -> dict[str, int]:
        with postgres_engine.connect() as connection:
            return dict(connection.execute(text(_WRITE_COUNTS)).mappings().one())

    before = counts()
    for user_id in (cast.a, cast.g, cast.w, cast.m, cast.d, cast.t, cast.o):
        client = _client(client_factory, user_id)
        for params in (
            {"view": "known"},
            {"view": "rumors"},
            {"view": "known", "lifecycle": "archived"},
            {"view": "known", "lifecycle": "all"},
            {"view": "recent", "limit": 1},
        ):
            assert _get(client, f, **params).status_code in (200, 403)
        for claim_id in (cast.draft, cast.canon, cast.archived_draft):
            assert _detail(client, f, claim_id).status_code in (200, 404)
    assert counts() == before


def test_additional_observation_archived_and_deleted_unpublished_detail_for_the_author(
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
) -> None:
    """Recorded beyond the plan's matrix: what A's detail read gives for the unpublished claims that
    no list shows (archived draft, archived rejected, deleted draft)."""
    author = _client(client_factory, cast.a)
    observed = {
        name: _detail(author, f, getattr(cast, name)).status_code
        for name in ("archived_draft", "archived_rejected", "deleted_draft")
    }
    assert observed == {"archived_draft": 200, "archived_rejected": 200, "deleted_draft": 404}, (
        observed
    )


# ---------------------------------------------------------------------------
# S01-T01: the publication filter (plan section 6.2, PA1-PA16)
# ---------------------------------------------------------------------------

_FORBIDDEN_PUBLICATION = {
    "code": "publication_browse_forbidden",
    "message": "Filtering Knowledge by publication is not available to you.",
}
_FORBIDDEN_ARCHIVE = {
    "code": "archive_browse_forbidden",
    "message": "You do not have permission to browse archived knowledge.",
}
_LIFECYCLE_CONFLICT = {
    "code": "publication_lifecycle_conflict",
    "message": "Unpublished claims cannot be combined with archived or all-lifecycle browsing.",
}
_MISMATCH = {
    "code": "cursor_filter_mismatch",
    "message": "The pagination cursor does not belong to this filter.",
}


def _items(response: Any) -> list[dict[str, Any]]:
    assert response.status_code == 200, response.text
    return list(response.json()["items"])


def _by_id(response: Any) -> dict[str, dict[str, Any]]:
    return {item["knowledge_item_id"]: item for item in _items(response)}


def _add_claims(
    engine: Engine, fx: Fixture, claims: list[tuple[str, str]], *, kind: str = "fact"
) -> list[uuid.UUID]:
    with engine.begin() as connection:
        return [_claim(connection, fx, name, canon, "active", kind=kind) for name, canon in claims]


def _membership_id(engine: Engine, campaign_id: uuid.UUID, user_id: uuid.UUID) -> uuid.UUID:
    with engine.connect() as connection:
        value = connection.execute(
            text(
                "SELECT campaign_membership_id FROM security.campaign_memberships "
                "WHERE campaign_id = :c AND user_id = :u"
            ),
            {"c": campaign_id, "u": user_id},
        ).scalar()
    assert isinstance(value, uuid.UUID)
    return value


def test_pa1_unpublished_lists_exactly_the_active_never_published_claims(
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
) -> None:
    client = _client(client_factory, cast.a)
    response = _get(client, f, view="known", publication="unpublished")
    assert _ids(response) == cast.active_unpublished_known
    body = response.json()
    assert body["publication_browse_available"] is True
    states = {
        i["knowledge_item_id"]: (i["canon_status"], i["lifecycle_status"]) for i in body["items"]
    }
    assert states == {
        str(cast.draft): ("draft", "active"),
        str(cast.proposed): ("proposed", "active"),
        str(cast.approved): ("approved", "active"),
        str(cast.rejected): ("rejected", "active"),
        str(cast.subject_draft): ("draft", "active"),
    }
    rumors = _get(client, f, view="rumors", publication="unpublished")
    assert _ids(rumors) == {cast.rumor_draft}
    assert _items(rumors)[0]["canon_status"] == "draft"


def test_pa2_published_lists_exactly_the_active_published_history(
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
) -> None:
    response = _get(_client(client_factory, cast.a), f, view="known", publication="published")
    assert _ids(response) == cast.published_active_known(f)
    statuses = {i["canon_status"] for i in response.json()["items"]}
    assert statuses == {"canon", "superseded", "deprecated"}
    assert all(i["lifecycle_status"] == "active" for i in response.json()["items"])


def test_pa3_omitting_the_filter_is_the_union_of_both_values_item_for_item(
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
) -> None:
    """Regression: the filter only narrows. The omitted list, which K1 pins, equals the two filtered
    lists put together with every item field identical."""
    client = _client(client_factory, cast.a)
    omitted = _by_id(_get(client, f, view="known"))
    published = _by_id(_get(client, f, view="known", publication="published"))
    unpublished = _by_id(_get(client, f, view="known", publication="unpublished"))
    assert not (set(published) & set(unpublished))
    assert omitted == {**published, **unpublished}
    assert {uuid.UUID(i) for i in omitted} == (
        cast.published_active_known(f) | cast.active_unpublished_known
    )


@pytest.mark.parametrize("lifecycle", ["archived", "all"])
def test_pa4_archived_browsing_is_published_history_and_refuses_unpublished(
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
    lifecycle: str,
) -> None:
    client = _client(client_factory, cast.a)
    omitted = _get(client, f, view="known", lifecycle=lifecycle)
    published = _get(client, f, view="known", lifecycle=lifecycle, publication="published")
    assert _items(published) == _items(omitted)
    assert _ids(published)
    refused = _get(client, f, view="known", lifecycle=lifecycle, publication="unpublished")
    assert refused.status_code == 422
    assert _refusal(refused) == _LIFECYCLE_CONFLICT
    assert set(refused.json()) == {"error"}
    assert str(cast.archived_draft) not in refused.text


def test_pa5_an_ineligible_caller_is_refused_the_filter_identically_and_keeps_their_list(
    postgres_engine: Engine,
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
) -> None:
    personas = {
        "G": (cast.g, {}, cast.canon_active_known(f)),
        "W": (cast.w, {}, {f.public_id}),
        "M": (cast.m, _member_perspective(f), {f.fact_id, f.private_id, f.public_id}),
        "T": (cast.t, {}, {f.public_id}),
        "O": (cast.o, {}, {f.public_id}),
    }

    def observe(*, lists_unchanged: bool) -> dict[str, Any]:
        seen: dict[str, Any] = {}
        for name, (user_id, params, expected) in personas.items():
            client = _client(client_factory, user_id)
            default = _get(client, f, view="known", **params)
            if lists_unchanged:
                assert _ids(default) == expected, name
            assert default.json()["publication_browse_available"] is False, name
            assert default.json()["archive_browse_available"] is False, name
            for value in ("published", "unpublished"):
                response = _get(client, f, view="known", publication=value, **params)
                assert response.status_code == 403, (name, value)
                assert set(response.json()) == {"error"}
                assert _refusal(response) == _FORBIDDEN_PUBLICATION, (name, value)
                for claim_id in cast.active_unpublished_known | {cast.rumor_draft}:
                    assert str(claim_id) not in response.text
                seen[f"{name}/{value}"] = _refusal(response)
        return seen

    with_unpublished = observe(lists_unchanged=True)
    # The same refusals in a world with no unpublished claim at all.
    with postgres_engine.begin() as connection:
        connection.execute(
            text("UPDATE core.entities SET canon_status_id = :c WHERE entity_id = ANY(:ids)"),
            {
                "c": status_id(connection, "canon_statuses", "canon"),
                "ids": [
                    *cast.active_unpublished_known,
                    cast.rumor_draft,
                    cast.archived_draft,
                    cast.archived_rejected,
                    cast.deleted_draft,
                ],
            },
        )
    # (Their default lists now include the claims that were just published, so only the refusals
    # and the flags are compared.)
    without_unpublished = observe(lists_unchanged=False)
    assert without_unpublished == with_unpublished


def test_pa6_check_order_and_unknown_value(
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
) -> None:
    for user_id in (cast.g, cast.w, cast.m):
        client = _client(client_factory, user_id)
        response = _get(client, f, view="known", lifecycle="archived", publication="unpublished")
        assert response.status_code == 403
        assert _refusal(response) == _FORBIDDEN_ARCHIVE
    # An unknown value is query validation (422), before eligibility, for every caller.
    reference = _get(_client(client_factory, cast.a), f, view="known", lifecycle="forged")
    assert reference.status_code == 422
    for user_id in (cast.a, cast.g, cast.m):
        client = _client(client_factory, user_id)
        response = _get(client, f, view="known", publication="bogus")
        assert response.status_code == 422
        assert response.json()["error"]["code"] == reference.json()["error"]["code"]
    # An eligible caller reaches the combination check.
    eligible = _get(
        _client(client_factory, cast.a), f, lifecycle="archived", publication="unpublished"
    )
    assert _refusal(eligible) == _LIFECYCLE_CONFLICT


def test_pa7_a_targeted_deny_removes_the_claim_before_filtering_and_paging(
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
) -> None:
    import base64

    client = _client(client_factory, cast.d)
    for params in ({}, {"publication": "published"}, {"publication": "unpublished"}):
        assert cast.x not in _ids(_get(client, f, view="known", **params)), params
    published_pages = _pages(client, f, limit=2, view="known", publication="published")
    seen = [i["knowledge_item_id"] for page in published_pages for i in page["items"]]
    assert str(cast.x) not in seen
    assert len(seen) == len(cast.published_active_known(f)) - 1
    for page in published_pages[:-1]:
        assert len(page["items"]) == 2 and page["next_cursor"] is not None
        assert str(cast.x) not in base64.urlsafe_b64decode(
            page["next_cursor"] + "=" * (-len(page["next_cursor"]) % 4)
        ).decode("utf-8")
    assert published_pages[-1]["next_cursor"] is None
    assert len(published_pages) == (len(seen) + 1) // 2


def test_pa8_the_filter_is_applied_before_paging(
    postgres_engine: Engine,
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
) -> None:
    states = ["draft", "proposed", "approved", "rejected", "draft"]
    names: list[tuple[str, str]] = []
    for index in range(5):
        names.append((f"Interleave {index * 2 + 1:02d} unpublished", states[index]))
        names.append((f"Interleave {index * 2 + 2:02d} published", "canon"))
    ids = _add_claims(postgres_engine, f, names)
    unpublished_ids = [str(ids[i]) for i in range(0, 10, 2)]
    published_ids = [str(ids[i]) for i in range(1, 10, 2)]
    client = _client(client_factory, cast.a)
    for value, expected in (("unpublished", unpublished_ids), ("published", published_ids)):
        pages = _pages(client, f, limit=2, view="known", q="Interleave", publication=value)
        assert [[i["knowledge_item_id"] for i in page["items"]] for page in pages] == [
            expected[0:2],
            expected[2:4],
            expected[4:5],
        ], value
        assert [page["next_cursor"] is None for page in pages] == [False, False, True], value


def _cursor(client: TestClient, fx: Fixture, **params: Any) -> str:
    cursor = _get(client, fx, limit=1, **params).json()["next_cursor"]
    assert cursor
    return str(cursor)


def test_pa9_a_cursor_identifies_its_request_scope(
    postgres_engine: Engine,
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
) -> None:
    client = _client(client_factory, cast.a)
    base = {"view": "known", "lifecycle": "active", "publication": "unpublished"}
    cursor = _cursor(client, f, **base)
    assert _get(client, f, limit=1, cursor=cursor, **base).status_code == 200

    def mismatch(**changes: Any) -> None:
        query = {**base, **changes}
        query = {key: value for key, value in query.items() if value is not None}
        response = _get(client, f, limit=1, cursor=cursor, **query)
        assert response.status_code == 400, (changes, response.text)
        assert _refusal(response) == _MISMATCH, changes

    mismatch(publication="published")
    mismatch(publication=None)
    mismatch(q="claim")
    mismatch(type="fact")
    mismatch(view="rumors")
    mismatch(include_public=False)
    mismatch(character_id=str(f.character_id))
    mismatch(party_id=str(f.party_id))
    mismatch(character_id=str(f.character_id), party_id=str(f.party_id))
    # The lifecycle is part of the scope too. (Under `unpublished` a lifecycle change is the
    # combination refusal, which comes first, so the check uses a `published` cursor.)
    published_cursor = _cursor(client, f, view="known", publication="published")
    changed = _get(
        client,
        f,
        view="known",
        publication="published",
        lifecycle="archived",
        limit=1,
        cursor=published_cursor,
    )
    assert changed.status_code == 400 and _refusal(changed) == _MISMATCH
    # Another campaign: a cursor minted in campaign B by the same GM is not valid in campaign A.
    other = _client(client_factory, cast.o)
    b_cursor = other.get(
        f"/campaigns/{cast.campaign_b_id}/knowledge", params={"view": "known", "limit": 1}
    ).json()["next_cursor"]
    assert b_cursor
    crossed = _get(other, f, view="known", limit=1, cursor=b_cursor)
    assert crossed.status_code == 400 and _refusal(crossed) == _MISMATCH
    # A preview cursor is not a list cursor.
    with postgres_engine.begin() as connection:
        connection.execute(
            text("""
                INSERT INTO security.role_capabilities (role_id, capability_id)
                SELECT mr.role_id, c.capability_id
                FROM security.membership_roles mr, security.capabilities c
                WHERE mr.campaign_membership_id = :m AND c.code = 'access.manage'
            """),
            {"m": f.gm_membership_id},
        )
    preview = _client(client_factory, cast.g).get(
        f"/campaigns/{f.campaign_id}/members/{f.player_membership_id}/preview/knowledge",
        params={"view": "known", **_member_perspective(f), "limit": 1},
    )
    assert preview.status_code == 200, preview.text
    preview_cursor = preview.json()["next_cursor"]
    assert preview_cursor
    member = _client(client_factory, cast.m)
    on_list = _get(
        member, f, view="known", limit=1, cursor=preview_cursor, **_member_perspective(f)
    )
    assert on_list.status_code == 400 and _refusal(on_list) == _MISMATCH
    # ...and the other way: a list cursor on the preview.
    list_cursor = _get(member, f, view="known", limit=1, **_member_perspective(f)).json()[
        "next_cursor"
    ]
    on_preview = _client(client_factory, cast.g).get(
        f"/campaigns/{f.campaign_id}/members/{f.player_membership_id}/preview/knowledge",
        params={"view": "known", **_member_perspective(f), "limit": 1, "cursor": list_cursor},
    )
    assert on_preview.status_code == 400
    # Pre-C21 names are a mismatch; malformed and other-endpoint cursors are still 422.
    for old in ("knowledge_by_statement", "knowledge_by_statement:archived", "knowledge_recent"):
        response = _get(client, f, view="known", cursor=_forged(old, ["a", str(uuid.uuid4())]))
        assert response.status_code == 400 and _refusal(response) == _MISMATCH, old
    for bad in ("not-a-cursor", _forged("world_entities", ["a", str(uuid.uuid4())])):
        response = _get(client, f, view="known", cursor=bad)
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "invalid_cursor"


def test_pa10_changes_between_pages(
    postgres_engine: Engine,
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
) -> None:
    ids = _add_claims(postgres_engine, f, [(f"Pagecase {n}", "draft") for n in range(1, 9)])
    client = _client(client_factory, cast.a)
    query = {"view": "known", "q": "Pagecase", "publication": "unpublished"}
    page1 = _get(client, f, limit=2, **query).json()
    assert [i["knowledge_item_id"] for i in page1["items"]] == [str(ids[0]), str(ids[1])]
    a_membership = _membership_id(postgres_engine, f.campaign_id, cast.a)
    with postgres_engine.begin() as connection:
        # #3 is published, #4 archived, #5 denied to A.
        connection.execute(
            text("UPDATE core.entities SET canon_status_id = :c WHERE entity_id = :i"),
            {"c": status_id(connection, "canon_statuses", "canon"), "i": ids[2]},
        )
        connection.execute(
            text("UPDATE core.entities SET lifecycle_status_id = :l WHERE entity_id = :i"),
            {"l": status_id(connection, "lifecycle_statuses", "archived"), "i": ids[3]},
        )
        make_resource_grant(
            connection,
            f.campaign_id,
            f.view_capability_id,
            grantee_campaign_membership_id=a_membership,
            knowledge_item_id=ids[4],
            effect="deny",
        )
    page2 = _get(client, f, limit=2, cursor=page1["next_cursor"], **query).json()
    assert [i["knowledge_item_id"] for i in page2["items"]] == [str(ids[5]), str(ids[6])]
    page3 = _get(client, f, limit=2, cursor=page2["next_cursor"], **query).json()
    assert [i["knowledge_item_id"] for i in page3["items"]] == [str(ids[7])]
    assert page3["next_cursor"] is None
    # Eligibility is re-decided on every page: losing the world role is a refusal, not fewer rows.
    with postgres_engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE security.world_memberships SET ended_at = now() "
                "WHERE world_id = :w AND user_id = :u"
            ),
            {"w": f.world_id, "u": cast.a},
        )
    refused = _get(client, f, limit=2, cursor=page2["next_cursor"], **query)
    assert refused.status_code == 403
    assert _refusal(refused) == _FORBIDDEN_PUBLICATION
    assert not any(str(i) in refused.text for i in ids)


def test_pa11_subjects_and_sources_keep_their_redaction(
    postgres_engine: Engine,
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
) -> None:
    a_membership = _membership_id(postgres_engine, f.campaign_id, cast.a)
    with postgres_engine.begin() as connection:
        hidden_subject = make_location(connection, f.world_id, name="Vault A cannot open")
        denied_claim = _claim(
            connection, f, "Claim about a denied subject", "draft", "active", subject=hidden_subject
        )
        make_resource_grant(
            connection,
            f.campaign_id,
            f.view_capability_id,
            grantee_campaign_membership_id=a_membership,
            entity_id=hidden_subject,
            effect="deny",
        )
    client = _client(client_factory, cast.a)
    visible = _by_id(_get(client, f, view="known", publication="unpublished"))
    openable = visible[str(cast.subject_draft)]
    assert openable["subject"] is not None and openable["subject"]["name"] == cast.subject_name
    assert openable["subject_entity_id"] == openable["subject"]["entity_id"]
    # The claim stays listed; only the subject it points at is withheld, with no hint left behind.
    hidden = visible[str(denied_claim)]
    assert hidden["subject"] is None and hidden["subject_entity_id"] is None
    assert (
        "Vault A cannot open" not in _get(client, f, view="known", publication="unpublished").text
    )
    # Unpublished claims come only from the canonical source, which carries no source ids.
    for item in visible.values():
        assert item["source_event_id"] is None and item["source_interaction_id"] is None


@pytest.mark.parametrize(
    "params",
    [
        {"view": "known", **{"character_id": "CHAR", "party_id": "PARTY"}},
        {"view": "rumors", **{"character_id": "CHAR", "party_id": "PARTY"}},
        {"view": "party_shared", **{"character_id": "CHAR", "party_id": "PARTY"}},
        {"view": "character_private", "character_id": "CHAR"},
        {"view": "recent"},
        {"view": "recent", "character_id": "CHAR", "party_id": "PARTY"},
        {"view": "public"},
    ],
)
def test_pa12_unpublished_in_audience_views_is_an_empty_page_not_an_error(
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
    params: dict[str, str],
) -> None:
    client = _client(client_factory, cast.a)
    query = {
        key: {"CHAR": str(f.character_id), "PARTY": str(f.party_id)}.get(value, value)
        for key, value in params.items()
    }
    response = _get(client, f, publication="unpublished", **query)
    assert response.status_code == 200, response.text
    assert response.json()["items"] == []
    assert response.json()["next_cursor"] is None
    assert response.json()["publication_browse_available"] is True


def test_pa13_search_and_type_compose_with_the_filter(
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
) -> None:
    client = _client(client_factory, cast.a)
    # "zulu" matches only the published canon claim.
    assert _ids(_get(client, f, view="known", q="zulu", publication="unpublished")) == set()
    assert _ids(_get(client, f, view="known", q="zulu", publication="published")) == {cast.canon}
    assert _ids(_get(client, f, view="known", q="hotel", publication="unpublished")) == {cast.draft}
    assert _ids(_get(client, f, view="known", q="hotel", publication="published")) == set()
    # `secret` is the type of the fixture's published private claim; no unpublished claim has it.
    assert _ids(_get(client, f, view="known", type="secret", publication="unpublished")) == set()
    assert _ids(_get(client, f, view="known", type="secret", publication="published")) == {
        f.private_id
    }
    assert _ids(_get(client, f, view="rumors", type="rumor", publication="unpublished")) == {
        cast.rumor_draft
    }


def test_pa14_every_listed_unpublished_claim_opens_by_id(
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
) -> None:
    client = _client(client_factory, cast.a)
    listed: set[uuid.UUID] = set()
    for view in ("known", "rumors"):
        listed |= _ids(_get(client, f, view=view, publication="unpublished"))
    assert listed == cast.active_unpublished_known | {cast.rumor_draft}
    for claim_id in listed:
        response = _detail(client, f, claim_id)
        assert response.status_code == 200, claim_id
        assert response.json()["knowledge_item_id"] == str(claim_id)


def test_pa15_the_preview_has_no_filter_and_never_offers_one(
    postgres_engine: Engine,
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
) -> None:
    with postgres_engine.begin() as connection:
        connection.execute(
            text("""
                INSERT INTO security.role_capabilities (role_id, capability_id)
                SELECT mr.role_id, c.capability_id
                FROM security.membership_roles mr, security.capabilities c
                WHERE mr.campaign_membership_id = :m AND c.code = 'access.manage'
            """),
            {"m": f.gm_membership_id},
        )
    client = _client(client_factory, cast.g)
    url = f"/campaigns/{f.campaign_id}/members/{f.player_membership_id}/preview/knowledge"
    plain = client.get(url, params={"view": "known", **_member_perspective(f)})
    assert plain.status_code == 200, plain.text
    assert plain.json()["publication_browse_available"] is False
    assert plain.json()["archive_browse_available"] is False
    for value in ("unpublished", "published", "bogus"):
        tampered = client.get(
            url, params={"view": "known", **_member_perspective(f), "publication": value}
        )
        assert tampered.status_code == 200, (value, tampered.text)
        assert tampered.json() == plain.json(), value
    assert _ids(plain) == {f.fact_id, f.private_id, f.public_id}


def test_pa16_nothing_is_written_and_a_repeat_is_identical(
    postgres_engine: Engine,
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
) -> None:
    """The preview is excluded: it is an existing audited read (`_audit_preview`) this slice does
    not touch, so it writes its audit row by design."""

    def counts() -> dict[str, int]:
        with postgres_engine.connect() as connection:
            return dict(connection.execute(text(_WRITE_COUNTS)).mappings().one())

    requests: list[tuple[uuid.UUID, dict[str, Any]]] = []
    for value in ("published", "unpublished"):
        for lifecycle in ("active", "archived", "all"):
            requests.append(
                (cast.a, {"view": "known", "lifecycle": lifecycle, "publication": value})
            )
        requests.append((cast.a, {"view": "rumors", "publication": value}))
        requests.append((cast.a, {"view": "recent", "publication": value}))
        requests.append((cast.d, {"view": "known", "publication": value}))
        requests.append((cast.g, {"view": "known", "publication": value}))
        requests.append((cast.m, {"view": "known", "publication": value, **_member_perspective(f)}))
    before = counts()
    for user_id, params in requests:
        client = _client(client_factory, user_id)
        first = _get(client, f, **params)
        second = _get(client, f, **params)
        assert first.status_code in (200, 403, 422), (params, first.text)
        assert first.status_code == second.status_code
        if first.status_code == 200:
            assert first.json() == second.json(), params
        else:
            assert _refusal(first) == _refusal(second), params
    assert counts() == before
