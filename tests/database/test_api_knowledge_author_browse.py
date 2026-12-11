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


def test_k12_cursor_binds_the_lifecycle_and_nothing_else_yet(
    client_factory: Callable[[uuid.UUID], TestClient],  # noqa: F811
    f: Fixture,  # noqa: F811
    cast: Cast,
) -> None:
    """The gap C21 closes (plan G3): the cursor identifies only its sort family and lifecycle."""
    client = _client(client_factory, cast.a)
    cursor = _get(client, f, view="known", limit=1).json()["next_cursor"]
    assert cursor
    mismatch = _get(client, f, view="known", lifecycle="archived", limit=1, cursor=cursor)
    assert mismatch.status_code == 400
    assert mismatch.json()["error"]["code"] == "cursor_filter_mismatch"
    garbage = _get(client, f, view="known", cursor="not-a-cursor")
    assert garbage.status_code == 422
    assert garbage.json()["error"]["code"] == "invalid_cursor"
    # Accepted today across a change of q, type, include_public and view within one sort family.
    for changed in (
        {"q": "claim"},
        {"type": "fact"},
        {"include_public": False},
        {"view": "rumors"},
    ):
        query = {"view": "known", "limit": 1, "cursor": cursor, **changed}
        assert _get(client, f, **query).status_code == 200, changed
    # A cursor of the other sort family is malformed for this view (422), not a filter mismatch.
    recent = _get(client, f, view="recent", limit=1).json()["next_cursor"]
    assert recent
    crossed = _get(client, f, view="known", cursor=recent)
    assert crossed.status_code == 422
    assert crossed.json()["error"]["code"] == "invalid_cursor"
    # A forged cursor carrying another lifecycle's keyset name is the 400, and an unknown name is 422.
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
