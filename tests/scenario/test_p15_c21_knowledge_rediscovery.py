# ruff: noqa: F811 - the imported fixtures are used by parameter name
"""P15-C21 cross-slice acceptance (plan section 8, X1 to X6): an author rediscovers an unpublished claim.

The slice suites prove each intent in depth: `tests/database/test_api_knowledge_author_browse.py` (K1-K14 and
PA1-PA16, the server) and `portal/src/pages/CampaignKnowledgePage.publication.test.tsx` (PB1-PB14, the portal over
a scripted `fetch`). This module proves the handoffs and the combined invariants, over real HTTP and a real database:
claims are created, moved through the lifecycle and archived by the production routes; people sign in with real
sessions; campaign B is created through the route on A's timeline and pinned explicitly to A's ruleset version; the only
rows written directly are the two kinds the product has no route for here (a world-role assignment, and the targeted
deny, which the sharing slices own).

`test_the_wire_names_the_portal_reads_are_the_names_the_server_sends` is the server-to-portal handoff: it reads the
literal refusal codes and flag names out of the portal sources and compares them with what the server answered in X1-X5.
It is a pin on the contract, not a browser run; the portal's own behavior over those names is the jsdom evidence of the
S02 suite.
"""

import re
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Connection, text

from tests.authoring_support import Actor, AuthoringHarness, harness_fixture_factory
from tests.builders import dnd5e_ids
from tests.content_support import ContentSetup, add_member
from tests.factories import lookup_id, make_resource_grant, make_world_role_assignment

pytestmark = pytest.mark.scenario

PORTAL = Path(__file__).resolve().parents[2] / "portal" / "src"

# What a read must leave exactly as it found it (the PA16 set, plus the lifecycle and sharing rows).
WRITE_COUNTS = (
    "SELECT (SELECT count(*) FROM audit.change_log) AS audit, "
    "(SELECT count(*) FROM security.idempotent_requests) AS idem, "
    "(SELECT count(*) FROM security.actor_idempotent_requests) AS actor_idem, "
    "(SELECT count(*) FROM narrative.events) AS events, "
    "(SELECT count(*) FROM knowledge.knowledge_items) AS claims, "
    "(SELECT count(*) FROM core.entities) AS entities, "
    "(SELECT COALESCE(sum(row_version), 0) FROM core.entities) AS versions, "
    "(SELECT count(*) FROM security.resource_grants) AS grants, "
    "(SELECT count(*) FROM security.world_memberships) AS world_memberships, "
    "(SELECT count(*) FROM campaign.party_knowledge) AS party_knowledge, "
    "(SELECT count(*) FROM knowledge.public_knowledge) AS public_knowledge"
)


class Cross:
    """One world, two campaigns on its one timeline, and the people who read it."""

    def __init__(self, harness: AuthoringHarness, connection: Connection) -> None:
        self.s = ContentSetup(harness, connection)
        self.connection = connection
        self.author: Actor = self.s.gm  # the world's creator: author in campaign A
        self.member: Actor = self.s.player  # plain member (campaign.view only)
        self.stranger: Actor = self.s.stranger  # a GM of another world
        self.cid = self.s.cid
        self.world_id = self.s.world_id

        # G: a campaign GM of A with no world role.
        self.campaign_gm = harness.new_actor("Campaign GM")
        add_member(connection, self.cid, self.campaign_gm.user_id, "gm")

        # A2: a second author (campaign GM plus a world role), the one who is denied and revoked.
        self.second = harness.new_actor("Second author")
        add_member(connection, self.cid, self.second.user_id, "gm")
        make_world_role_assignment(connection, self.world_id, self.second.user_id, "world_editor")
        self.second_world_role = self._world_role_id(self.second)

        # Campaign B: the same timeline and the same ruleset version, pinned explicitly at creation.
        timeline_id, version_id = connection.execute(
            text(
                "SELECT timeline_id, ruleset_version_id FROM campaign.campaigns WHERE campaign_id = :c"
            ),
            {"c": self.cid},
        ).one()
        _ruleset_id, expected_version = dnd5e_ids(connection)
        assert version_id == expected_version  # A was created with the pinned version
        created = self.author.post(
            "/campaigns",
            {
                "timeline_id": str(timeline_id),
                "ruleset_version_id": str(version_id),
                "name": "Campaign B",
                "description": None,
            },
            key=self.author.fresh_key(),
        )
        assert created.status_code == 201, created.text
        self.cid_b: str = created.json()["campaign_id"]
        pinned_b = connection.execute(
            text("SELECT ruleset_version_id FROM campaign.campaigns WHERE campaign_id = :c"),
            {"c": self.cid_b},
        ).scalar_one()
        assert pinned_b == version_id

        # O: a world editor and a GM of B who is only a plain member of A.
        self.other_gm = harness.new_actor("GM of campaign B")
        make_world_role_assignment(connection, self.world_id, self.other_gm.user_id, "world_editor")
        add_member(connection, self.cid_b, self.other_gm.user_id, "gm")
        add_member(connection, self.cid, self.other_gm.user_id, "player")

    def _world_role_id(self, actor: Actor) -> uuid.UUID:
        value = self.connection.execute(
            text(
                "SELECT world_membership_id FROM security.world_memberships "
                "WHERE world_id = :w AND user_id = :u"
            ),
            {"w": self.world_id, "u": actor.user_id},
        ).scalar_one()
        assert isinstance(value, uuid.UUID)
        return value

    # -- production routes ------------------------------------------------------------------------
    def create_claim(self, statement: str, actor: Actor | None = None) -> dict[str, Any]:
        who = actor or self.author
        response = who.post(
            self.s.url("knowledge"),
            {
                "statement": statement,
                "knowledge_type": "fact",
                "truth_status": "true",
                "sensitivity": "secret",
            },
            key=who.fresh_key(),
        )
        assert response.status_code == 201, response.text
        return dict(response.json())

    def claim_id(self, claim: dict[str, Any]) -> str:
        return str(claim["knowledge_item_id"])

    def transition(self, claim_id: str, action: str, version: int, **extra: Any) -> int:
        response = self.author.post(
            self.s.lifecycle(claim_id, f"/{action}"),
            {"expected_row_version": version, **extra},
            key=self.author.fresh_key(),
        )
        assert response.status_code == 200, response.text
        return int(response.json()["row_version"])

    def publish(self, claim_id: str, version: int) -> int:
        for action in ("submit-for-review", "approve", "publish"):
            version = self.transition(claim_id, action, version)
        return version

    def read(self, actor: Actor, *, cid: str | None = None, **params: Any) -> Any:
        return actor.get(f"/campaigns/{cid or self.cid}/knowledge", **{"limit": 100, **params})

    def ids(self, response: Any) -> list[str]:
        assert response.status_code == 200, response.text
        return [item["knowledge_item_id"] for item in response.json()["items"]]

    def pages(self, actor: Actor, limit: int, **params: Any) -> list[dict[str, Any]]:
        pages: list[dict[str, Any]] = []
        cursor: str | None = None
        for _ in range(50):
            query = {"limit": limit, **params, **({"cursor": cursor} if cursor else {})}
            response = actor.get(f"/campaigns/{self.cid}/knowledge", **query)
            assert response.status_code == 200, response.text
            body = response.json()
            pages.append(body)
            cursor = body["next_cursor"]
            if cursor is None:
                return pages
        raise AssertionError("paging did not end")

    def counts(self) -> dict[str, int]:
        return dict(self.connection.execute(text(WRITE_COUNTS)).mappings().one())


@pytest.fixture
def harness(db_connection: Connection) -> Iterator[AuthoringHarness]:
    yield from harness_fixture_factory()(db_connection)


@pytest.fixture
def cx(harness: AuthoringHarness, db_connection: Connection) -> Cross:
    return Cross(harness, db_connection)


def refusal(response: Any) -> dict[str, Any]:
    body = response.json()
    assert set(body) == {"error"}, body
    assert set(body["error"]) == {"code", "message", "correlation_id"}, body
    return dict(body["error"])


def test_x1_an_author_finds_a_new_draft_page_by_page_opens_it_and_sees_it_move_to_published(
    cx: Cross,
) -> None:
    published_already = cx.create_claim("An older settled claim alpha")
    cx.publish(cx.claim_id(published_already), published_already["row_version"])
    drafts = [cx.create_claim(f"Draft claim number {n}") for n in range(5)]
    wanted = cx.claim_id(drafts[2])

    # Paged two at a time under `unpublished`: every draft exactly once, none of the published claim.
    pages = cx.pages(cx.author, 2, view="known", publication="unpublished")
    seen = [item["knowledge_item_id"] for page in pages for item in page["items"]]
    assert sorted(seen) == sorted(cx.claim_id(d) for d in drafts)
    assert len(seen) == len(set(seen))
    assert len(pages) == 3
    assert all(page["publication_browse_available"] is True for page in pages)
    assert all(page["archive_browse_available"] is True for page in pages)
    listed = next(i for page in pages for i in page["items"] if i["knowledge_item_id"] == wanted)
    assert listed["canon_status"] == "draft"  # the author-only state the portal badges
    assert listed["lifecycle_status"] == "active"

    # The same filter, then the claim itself: the author opens it from the list.
    opened = cx.author.get(f"/campaigns/{cx.cid}/knowledge/{wanted}")
    assert opened.status_code == 200, opened.text
    assert opened.json()["knowledge_item_id"] == wanted

    # After approval and publication it is under `published` and no longer under `unpublished`.
    version = drafts[2]["row_version"]
    for action in ("submit-for-review", "approve"):
        version = cx.transition(wanted, action, version)
    assert wanted in cx.ids(
        cx.read(cx.author, view="known", publication="unpublished")
    )  # approved: still unpublished
    cx.transition(wanted, "publish", version)
    assert wanted in cx.ids(cx.read(cx.author, view="known", publication="published"))
    assert wanted not in cx.ids(cx.read(cx.author, view="known", publication="unpublished"))
    unfiltered = cx.ids(cx.read(cx.author, view="known"))
    assert wanted in unfiltered  # omitting the filter is the union


def test_x2_a_campaign_gm_a_member_and_a_gm_of_another_campaign_never_list_it_and_are_refused_the_filter(
    cx: Cross,
) -> None:
    draft = cx.claim_id(cx.create_claim("A draft only authors may find"))
    members = {
        "campaign-only GM": cx.campaign_gm,
        "member": cx.member,
        "GM of campaign B (a plain member here)": cx.other_gm,
    }
    for label, actor in members.items():
        for view in ("known", "rumors", "recent"):
            body = cx.read(actor, view=view)
            assert body.status_code == 200, (label, view, body.text)
            assert draft not in cx.ids(body), (label, view)
            assert body.json()["publication_browse_available"] is False, label
            assert body.json()["archive_browse_available"] is False, label
        for value in ("published", "unpublished"):
            response = cx.read(actor, view="known", publication=value)
            assert response.status_code == 403, (label, value)
            assert refusal(response)["code"] == "publication_browse_forbidden", label
        detail = actor.get(f"/campaigns/{cx.cid}/knowledge/{draft}")
        assert detail.status_code in (403, 404), (label, detail.status_code)

    # Campaign isolation: a GM of another world has no access to this campaign at all, and campaign B (same
    # world, an author there) is a different campaign, so its list is read by its own authority only.
    outsider = cx.read(cx.stranger, view="known", publication="unpublished")
    assert outsider.status_code in (403, 404)
    assert draft not in outsider.text
    in_b = cx.read(cx.other_gm, cid=cx.cid_b, view="known", publication="unpublished")
    assert in_b.status_code == 200, in_b.text  # a world editor and GM of B is an author there
    assert refusal(cx.read(cx.other_gm, view="known", publication="unpublished"))["code"] == (
        "publication_browse_forbidden"
    )  # and the same person in A is refused: authority is never carried between campaigns


def test_x3_a_targeted_deny_removes_it_for_the_author_under_every_value(cx: Cross) -> None:
    claim = cx.claim_id(cx.create_claim("A draft denied to the second author"))
    other = cx.claim_id(cx.create_claim("A draft left visible"))
    membership = cx.connection.execute(
        text(
            "SELECT campaign_membership_id FROM security.campaign_memberships "
            "WHERE campaign_id = :c AND user_id = :u"
        ),
        {"c": cx.cid, "u": cx.second.user_id},
    ).scalar_one()
    make_resource_grant(
        cx.connection,
        uuid.UUID(cx.cid),
        lookup_id(cx.connection, "security", "capabilities", "capability_id", "campaign.view"),
        grantee_campaign_membership_id=membership,
        knowledge_item_id=uuid.UUID(claim),
        effect="deny",
    )
    before = {claim, other}
    assert before <= set(cx.ids(cx.read(cx.author, view="known", publication="unpublished")))
    for params in (
        {"view": "known"},
        {"view": "known", "publication": "unpublished"},
        {"view": "known", "publication": "published"},
        {"view": "rumors"},
        {"view": "recent"},
    ):
        ids = cx.ids(cx.read(cx.second, **params))
        assert claim not in ids, params
        if params == {"view": "known"} or params.get("publication") == "unpublished":
            assert other in ids, (
                params
            )  # only the denied claim goes; the author's other drafts stay
    # Paged the same way: the deny applies before paging, so it never leaves a hole or a short page.
    pages = cx.pages(cx.second, 1, view="known", publication="unpublished")
    assert claim not in [i["knowledge_item_id"] for p in pages for i in p["items"]]
    assert other in [i["knowledge_item_id"] for p in pages for i in p["items"]]
    assert cx.second.get(f"/campaigns/{cx.cid}/knowledge/{claim}").status_code == 404


def test_x4_losing_world_private_read_between_pages_makes_the_next_page_403(cx: Cross) -> None:
    for n in range(4):
        cx.create_claim(f"Draft before revocation {n}")
    first = cx.read(cx.second, view="known", publication="unpublished", limit=2)
    assert first.status_code == 200, first.text
    cursor = first.json()["next_cursor"]
    assert cursor is not None

    # The world role is withdrawn between the pages.
    cx.connection.execute(
        text("DELETE FROM security.world_memberships WHERE world_membership_id = :m"),
        {"m": cx.second_world_role},
    )

    second = cx.read(cx.second, view="known", publication="unpublished", limit=2, cursor=cursor)
    assert second.status_code == 403, second.text
    error = refusal(second)
    assert error["code"] == "publication_browse_forbidden"
    assert "Draft before" not in second.text  # nothing of the list rides on the refusal
    # The same person now reads the ordinary list, without the author flags or any unpublished claim.
    plain = cx.read(cx.second, view="known")
    assert plain.status_code == 200
    assert plain.json()["publication_browse_available"] is False
    assert not any(i["statement"].startswith("Draft before") for i in plain.json()["items"])


def test_x5_an_archived_draft_is_absent_from_active_refused_under_archived_and_in_the_review_queue(
    cx: Cross,
) -> None:
    draft = cx.create_claim("A draft that gets archived")
    claim = cx.claim_id(draft)
    cx.transition(claim, "archive", draft["row_version"], reason="No longer needed")

    assert claim not in cx.ids(cx.read(cx.author, view="known", publication="unpublished"))
    assert claim not in cx.ids(cx.read(cx.author, view="known", lifecycle="archived"))
    assert claim not in cx.ids(
        cx.read(cx.author, view="known", lifecycle="all")
    )  # published history only
    for lifecycle in ("archived", "all"):
        response = cx.read(cx.author, view="known", lifecycle=lifecycle, publication="unpublished")
        assert response.status_code == 422, (lifecycle, response.text)
        assert refusal(response)["code"] == "publication_lifecycle_conflict"
    # `published` beside a lifecycle is the same as omitting it.
    assert cx.ids(
        cx.read(cx.author, view="known", lifecycle="archived", publication="published")
    ) == cx.ids(cx.read(cx.author, view="known", lifecycle="archived"))

    queue = cx.author.get(f"/campaigns/{cx.cid}/review-queue", status="archived")
    assert queue.status_code == 200, queue.text
    assert claim in [item["entity_id"] for item in queue.json()["items"]]
    # The portal's link to the queue is real: a member cannot read it.
    assert cx.member.get(f"/campaigns/{cx.cid}/review-queue", status="archived").status_code in (
        403,
        404,
    )


def test_x6_no_read_writes_a_row_and_a_retry_repeats_the_same_answer(cx: Cross) -> None:
    claim = cx.claim_id(cx.create_claim("A draft read many times"))
    for n in range(3):
        cx.create_claim(f"More drafts {n}")
    cx.publish(
        cx.claim_id(published := cx.create_claim("Published for the read matrix")),
        published["row_version"],
    )
    first_page = cx.read(cx.author, view="known", publication="unpublished", limit=2)
    cursor = first_page.json()["next_cursor"]

    requests: list[tuple[Actor, dict[str, Any]]] = []
    for actor in (cx.author, cx.second, cx.campaign_gm, cx.member, cx.other_gm):
        for publication in (None, "published", "unpublished"):
            for lifecycle in ("active", "archived", "all"):
                params: dict[str, Any] = {"view": "known", "lifecycle": lifecycle}
                if publication is not None:
                    params["publication"] = publication
                requests.append((actor, params))
    requests.append(
        (cx.author, {"view": "known", "publication": "unpublished", "limit": 2, "cursor": cursor})
    )
    # A cursor reused under another filter, and a malformed one: refusals are reads too.
    requests.append(
        (cx.author, {"view": "known", "publication": "published", "limit": 2, "cursor": cursor})
    )
    requests.append((cx.author, {"view": "known", "cursor": "not-a-cursor"}))

    before = cx.counts()
    for actor, params in requests:
        first = cx.read(actor, **params)
        second = cx.read(actor, **params)  # the portal's Retry: the identical GET
        assert first.status_code == second.status_code, params
        if first.status_code == 200:
            assert first.json() == second.json(), params
        else:
            first_error, second_error = refusal(first), refusal(second)
            assert first_error["code"] == second_error["code"], params
    for actor in (cx.author, cx.second, cx.member):
        detail = actor.get(f"/campaigns/{cx.cid}/knowledge/{claim}")
        assert detail.status_code in (200, 403, 404)
    assert cx.counts() == before


def test_the_cursor_belongs_to_its_request_across_the_whole_journey(cx: Cross) -> None:
    for n in range(5):
        cx.create_claim(f"Cursor draft {n}")
    first = cx.read(cx.author, view="known", publication="unpublished", limit=2)
    cursor = first.json()["next_cursor"]
    base = {"view": "known", "limit": 2, "cursor": cursor}

    same = cx.read(cx.author, **base, publication="unpublished")
    assert same.status_code == 200
    for label, changed in (
        ("another publication", {"publication": "published"}),
        ("no publication", {}),
        ("another search", {"publication": "unpublished", "q": "Cursor"}),
        ("another view", {"publication": "unpublished", "view": "rumors"}),
    ):
        response = cx.read(cx.author, **{**base, **changed})
        assert response.status_code == 400, (label, response.text)
        assert refusal(response)["code"] == "cursor_filter_mismatch", label
    assert refusal(cx.read(cx.author, view="known", cursor="@@"))["code"] == "invalid_cursor"


def test_the_wire_names_the_portal_reads_are_the_names_the_server_sends(cx: Cross) -> None:
    """The server-to-portal handoff, pinned: the refusal codes and flag/field names in the portal sources are the
    ones the live server used in this module. A rename on either side fails here, before a reader sees a dead end."""
    cx.create_claim("A draft for the wire check")
    cx.create_claim("A second draft, so there is a second page")
    sent_codes: set[str] = set()
    ok = cx.read(cx.author, view="known", publication="unpublished").json()
    assert {
        "publication_browse_available",
        "archive_browse_available",
        "next_cursor",
        "items",
    } <= set(ok)
    assert {"canon_status", "lifecycle_status"} <= set(ok["items"][0])
    sent_codes.add(refusal(cx.read(cx.member, view="known", publication="unpublished"))["code"])
    sent_codes.add(refusal(cx.read(cx.member, view="known", lifecycle="archived"))["code"])
    sent_codes.add(
        refusal(cx.read(cx.author, view="known", lifecycle="all", publication="unpublished"))[
            "code"
        ]
    )
    cursor = cx.read(cx.author, view="known", publication="unpublished", limit=1).json()[
        "next_cursor"
    ]
    assert cursor is not None
    sent_codes.add(refusal(cx.read(cx.author, view="known", cursor=cursor, limit=1))["code"])
    sent_codes.add(refusal(cx.read(cx.author, view="known", cursor="@@"))["code"])

    portal_codes = set(
        re.findall(
            r'"((?:publication|archive)_browse_forbidden|publication_lifecycle_conflict|cursor_filter_mismatch|invalid_cursor)"',
            (PORTAL / "hooks" / "useKnowledgeItems.ts").read_text(encoding="utf-8"),
        )
    )
    assert (
        sent_codes
        == portal_codes
        == {
            "publication_browse_forbidden",
            "archive_browse_forbidden",
            "publication_lifecycle_conflict",
            "cursor_filter_mismatch",
            "invalid_cursor",
        }
    )
    flags = (PORTAL / "components" / "KnowledgeItemsBoundary.tsx").read_text(encoding="utf-8")
    assert "publication_browse_available" in flags and "archive_browse_available" in flags
    card = (PORTAL / "components" / "KnowledgeCard.tsx").read_text(encoding="utf-8")
    assert "canon_status" in card and "lifecycle_status" in card
    types = (PORTAL / "types" / "knowledge.ts").read_text(encoding="utf-8")
    assert "publication_browse_available" in types
