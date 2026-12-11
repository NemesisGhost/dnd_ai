"""R01 S1: the route-pending inventory (plan section 6.5, rule 1b), derived from the S0 manifest.

Rule 1 (the `R01_PENDING` call-site pin) reaches only commands that call a scope helper. The 21
route-capability-only routes call none, and the eight engine routes end their transaction early, so
the plan's opening point is the ROUTE: `R01_PENDING_ROUTES` lists every write route inside R01's
bound whose handler is not yet migrated to a final plan. This file pins it:

- the generated module is the one the live route table produces (stale = the test fails);
- every route inside R01's bound is pending or finalized, never both, never neither;
- in S1 NO production route is finalized: every one of them is pending, and none is presented as
  protected (the mapping names pending routes only);
- the families of the routes that have no scope helper are pinned by the S0 manifest findings.

The pending set only shrinks. The exact counts below are S1's; a slice that migrates a route moves it
out of the pending mapping (and into `R01_FINALIZED_ROUTES`) in the same change.
"""

import json
from collections import Counter

import pytest

from dnd_ai.api.app import create_app
from dnd_ai.api.r01_pending_routes import (
    R01_EXCLUDED_WORLD_ROUTES,
    R01_FINALIZED_ROUTES,
    R01_PENDING_ROUTES,
)
from dnd_ai.api.r01_route_plans import UnclassifiedRouteError, route_is_pending
from tests.r01_manifest import (
    _C11S02_ROUTES as C11S02_ROUTES,
)
from tests.r01_manifest import (
    _C11S02T02_ROUTES as C11S02T02_ROUTES,
)
from tests.r01_manifest import (
    _C12_ROUTES as C12_ROUTES,
)
from tests.r01_manifest import (
    _C13S02T02_ROUTES as C13S02T02_ROUTES,
)
from tests.r01_manifest import (
    _C14S02T02_ROUTES as C14S02T02_ROUTES,
)
from tests.r01_manifest import (
    _C20_S01_T02_ROUTES as C20_S01_T02_ROUTES,
)
from tests.r01_manifest import (
    _C20_S02_ROUTES as C20_S02_ROUTES,
)
from tests.r01_manifest import (
    _C20_S03_ROUTES as C20_S03_ROUTES,
)
from tests.r01_manifest import (
    _S3_ROUTES as S3_ROUTES,
)
from tests.r01_manifest import (
    _S4_ROUTES as S4_ROUTES,
)
from tests.r01_manifest import (
    _S4B_ROUTES as S4B_ROUTES,
)
from tests.r01_manifest import (
    _S5D_ROUTES as S5D_ROUTES,
)
from tests.r01_manifest import (
    _S5E1_ROUTES as S5E1_ROUTES,
)
from tests.r01_manifest import (
    _S5E2_ROUTES as S5E2_ROUTES,
)
from tests.r01_manifest import (
    _S5E2_TRANSFER_ROUTES as S5E2_TRANSFER_ROUTES,
)
from tests.r01_manifest import (
    _S5E3_ROUTES as S5E3_ROUTES,
)
from tests.r01_manifest import (
    _S5E4_ROUTES as S5E4_ROUTES,
)
from tests.r01_manifest import (
    _S5E5_ROUTES as S5E5_ROUTES,
)
from tests.r01_manifest import (
    _S5E6_ROUTES as S5E6_ROUTES,
)
from tests.r01_manifest import (
    E1_ROUTES,
    E2_ROUTES,
    E3_ROUTES,
    E4_ROUTES,
    MANIFEST_PATH,
    MIGRATED_ROUTES,
    OUTSIDE_R01,
    PENDING_ROUTES_PATH,
    build_manifest,
    render_pending_routes,
)
from tests.unit.test_r01_route_manifest import ENGINE_EARLY_COMMIT, ROUTE_CAPABILITY_ONLY

pytestmark = pytest.mark.unit


def _manifest() -> list[dict[str, object]]:
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def _inside() -> list[dict[str, object]]:
    return [r for r in _manifest() if r["family"] != OUTSIDE_R01]


def test_the_committed_pending_module_is_the_regenerated_one() -> None:
    expected = render_pending_routes(build_manifest(create_app()))
    actual = PENDING_ROUTES_PATH.read_text(encoding="utf-8").replace("\r\n", "\n")
    assert actual == expected, "regenerate with: uv run python -m tests.r01_manifest"


def test_every_route_inside_r01s_bound_is_pending_finalized_or_excluded_exactly_once() -> None:
    keys = {(str(r["method"]), str(r["path"])) for r in _inside()}
    pending = set(R01_PENDING_ROUTES)
    finalized = set(R01_FINALIZED_ROUTES)
    excluded = set(R01_EXCLUDED_WORLD_ROUTES)
    assert pending & finalized == set()
    assert excluded & (pending | finalized) == set()
    assert pending | finalized | excluded == keys
    assert finalized == set(MIGRATED_ROUTES)
    assert len(excluded) == 5 and all(path.startswith("/worlds/") for _, path in excluded)


def test_the_finalized_routes_are_s2s_six_s3s_71_s4s_54_s4bs_21_s5ds_5_s5e1s_3_s5e2s_5_s5e3s_1_s5e4s_5_s5e5s_6_and_s5e6s_2() -> (
    None
):
    """S2 migrated the public-profile save, legacy copy, player-profile copy and release, and the
    revelation create and revoke: 6 of the 192 routes inside R01's bound. S3 migrates the 71
    definition authoring and lifecycle routes of the `authoring_scope` family. S4 migrates the 54 campaign
    operation routes of the `operation_scope` family. S4b migrates the 21 routes of the
    `route_capability_only` family. S5-D migrates five access-management routes: the two invitation routes
    (keyed pre-write) and the three post-write Foundry routes. S5-E1 migrates the three campaign lifecycle
    routes (update, archive, reactivate; keyed-optional pre-write). S5-E2 migrates five membership routes (add member; assign, change and revoke a role: keyed-optional pre-write;
    ownership transfer: unkeyed pre-write, plan 6.27.4). S5-E3 migrates end campaign membership (keyed-optional
    pre-write, plan 6.30). S5-E4 migrates the two resource-grant and three character-relationship routes
    (keyed-optional pre-write, plan 6.31). S5-E5 migrates the six access-group routes (keyed-optional pre-write,
    plan 6.34). S5-E6 migrates the two reveal-delegation routes (unkeyed pre-write, plan 6.36). 179 are finalized;
    the 5 world routes are the explicit planned exclusions (neither finalized nor pending) and the 8 engine routes stay pending."""
    # R01 E1 (plan 6.45): the proposal-review route moved from pending to finalized: 180 / 7 / 5.
    # R01 E2 (plan 6.48): the two AI provider routes moved the same way: 182 / 5 / 5; R01 E3: the Foundry combat
    # sync did too: 183 / 4 / 5; R01 E4 (plan 6.54) the four reference-corpus routes: 187 / 0 / 5; P15-C11-S02-T01
    # (the three keyed control-assignment routes): 190 / 0 / 5; P15-C11-S02-T02 (the two unkeyed assign-control
    # delegation routes): 192 / 0 / 5.
    assert (
        len(R01_FINALIZED_ROUTES) == 209
    )  # +4 P15-C20-S03-T02 controller item intents; +4 P15-C20-S02-T02 (two controller condition intents, two designation routes); +1 P15-C20-S02-T01 controller resource intent; +2 P15-C20-S01-T02 controller hit-point intents; +1 P15-C20-S01-T01 canonical temporary-hit-points route; +1 P15-C19-S01-T01 item-ownership route; 192 + P15-C12-S01-T02 controller profile edit + 2 P15-C13-S02-T02 authoring-delegation grant and revoke + P15-C14-S02-T02 character portrayal save
    assert len(R01_PENDING_ROUTES) == 0 and len(R01_EXCLUDED_WORLD_ROUTES) == 5
    assert set(R01_FINALIZED_ROUTES) >= E4_ROUTES and len(E4_ROUTES) == 4
    assert set(R01_FINALIZED_ROUTES) >= E3_ROUTES and len(E3_ROUTES) == 1
    assert set(R01_FINALIZED_ROUTES) >= E1_ROUTES and len(E1_ROUTES) == 1
    assert set(R01_FINALIZED_ROUTES) >= E2_ROUTES and len(E2_ROUTES) == 2
    s2 = {
        route
        for route in R01_FINALIZED_ROUTES
        if route
        not in S3_ROUTES
        | S4_ROUTES
        | S4B_ROUTES
        | S5D_ROUTES
        | S5E1_ROUTES
        | S5E2_ROUTES
        | S5E2_TRANSFER_ROUTES
        | S5E3_ROUTES
        | S5E4_ROUTES
        | S5E5_ROUTES
        | S5E6_ROUTES
        | C11S02_ROUTES
        | C11S02T02_ROUTES
        | C12_ROUTES  # P15-C12-S01-T02: the controller profile edit
        | C20_S01_T02_ROUTES  # P15-C20-S01-T02: the two controller hit-point intents
        | C20_S02_ROUTES  # P15-C20-S02: the controller resource, condition and designation routes
        | C20_S03_ROUTES  # P15-C20-S03-T02: the four controller item intents
        | C13S02T02_ROUTES  # P15-C13-S02-T02: the authoring-delegation grant and revoke
        | C14S02T02_ROUTES  # P15-C14-S02-T02: the character portrayal save
        | E1_ROUTES
        | E2_ROUTES
        | E3_ROUTES
        | E4_ROUTES
    }
    assert {
        path.rsplit("/campaigns/{campaign_id}/characters/{character_id}/", 1)[-1] for _, path in s2
    } == {
        "public-profile/draft",
        "public-profile/draft/copy-legacy",
        "public-profile/draft/copy-player-profile",
        "public-profile/releases",
        "revelations",
        "revelations/{character_revelation_id}/revoke",
    }
    assert len(S3_ROUTES) == 71
    assert set(R01_FINALIZED_ROUTES) >= S3_ROUTES
    assert len(S4_ROUTES) == 55  # 54 + P15-C19-S01-T01 item-ownership route
    assert set(R01_FINALIZED_ROUTES) >= S4_ROUTES
    assert len(S4B_ROUTES) == 22  # 21 + P15-C20-S01-T01 canonical temporary-hit-points route
    assert set(R01_FINALIZED_ROUTES) >= S4B_ROUTES
    assert len(S5D_ROUTES) == 5
    assert set(R01_FINALIZED_ROUTES) >= S5D_ROUTES
    assert len(S5E2_ROUTES) == 4
    assert set(R01_FINALIZED_ROUTES) >= S5E2_ROUTES | S5E2_TRANSFER_ROUTES
    assert len(S5E2_TRANSFER_ROUTES) == 1
    assert len(S5E3_ROUTES) == 1
    assert set(R01_FINALIZED_ROUTES) >= S5E3_ROUTES
    assert not S5E3_ROUTES & (S5E2_ROUTES | S5E2_TRANSFER_ROUTES | S5E1_ROUTES | S5D_ROUTES)
    assert len(S5E4_ROUTES) == 5
    assert set(R01_FINALIZED_ROUTES) >= S5E4_ROUTES
    assert len(S5E6_ROUTES) == 2
    assert set(R01_FINALIZED_ROUTES) >= S5E6_ROUTES
    # P15-C11-S02-T01: the three keyed control-assignment routes (pre-write, access management)
    assert len(C11S02_ROUTES) == 3
    assert set(R01_FINALIZED_ROUTES) >= C11S02_ROUTES
    assert not S5E6_ROUTES & (
        S5E5_ROUTES
        | S5E4_ROUTES
        | S5E3_ROUTES
        | S5E2_ROUTES
        | S5E2_TRANSFER_ROUTES
        | S5E1_ROUTES
        | S5D_ROUTES
    )
    assert len(S5E5_ROUTES) == 6
    assert set(R01_FINALIZED_ROUTES) >= S5E5_ROUTES
    assert not S5E5_ROUTES & (
        S5E4_ROUTES | S5E3_ROUTES | S5E2_ROUTES | S5E2_TRANSFER_ROUTES | S5E1_ROUTES | S5D_ROUTES
    )
    assert not S5E4_ROUTES & (
        S5E3_ROUTES | S5E2_ROUTES | S5E2_TRANSFER_ROUTES | S5E1_ROUTES | S5D_ROUTES
    )
    assert not (S5D_ROUTES | S5E1_ROUTES) & S5E2_ROUTES
    assert len(S5E1_ROUTES) == 3
    assert set(R01_FINALIZED_ROUTES) >= S5E1_ROUTES
    assert not S5D_ROUTES & S5E1_ROUTES
    assert not S3_ROUTES & S4_ROUTES
    assert not (S3_ROUTES | S4_ROUTES) & S4B_ROUTES
    assert not (S3_ROUTES | S4_ROUTES | S4B_ROUTES) & S5D_ROUTES
    assert not (S3_ROUTES | S4_ROUTES | S4B_ROUTES | S5D_ROUTES) & S5E1_ROUTES
    # the DELETE routes are the reference-corpus source removal (S4b-5) and S5-D's two Foundry revocations
    assert {method for method, _ in R01_FINALIZED_ROUTES} == {"POST", "DELETE"}
    assert {route for route in R01_FINALIZED_ROUTES if route[0] == "DELETE"} == {
        ("DELETE", "/campaigns/{campaign_id}/reference-corpus/sources/{source_document_id}"),
        (
            "DELETE",
            "/campaigns/{campaign_id}/reference-corpus/grants/{reference_source_campaign_id}",
        ),  # R01 E4
        ("DELETE", "/campaigns/{campaign_id}/foundry/connections/{foundry_connection_id}"),
        ("DELETE", "/campaigns/{campaign_id}/foundry/devices/{foundry_device_id}"),
    }


def test_the_pending_counts_by_family_are_pinned() -> None:
    """8 distinct pending routes, the engine routes (S5-F: the five world routes moved to the explicit exclusion set; was 13: 192 at S1 less S2's six, S3's 71, S4's 54, S4b's 21, S5-D's 5, S5-E1's 3, S5-E2's 5, S5-E3's 1, S5-E4's 5, S5-E5's 6 and S5-E6's 2). The manifest
    has 192 inside records: S5-E5 removed the duplicated `@router.post` of the members route (B-4), so no
    (method, path) is registered twice any more. No route-capability-only route is pending any more."""
    assert (
        dict(Counter(R01_PENDING_ROUTES.values())) == {}
    )  # R01 E4: nothing is pending in production
    records = Counter(str(r["family"]) for r in _inside())
    # 32 at S5-E5 (which removed the duplicated members decorator, B-4) + the three P15-C11-S02-T01 control routes
    # + the two P15-C11-S02-T02 delegation routes + the two P15-C13-S02-T03 authoring-delegation routes (pre-write)
    assert records["access_management"] == 39
    duplicated = [
        key
        for key, count in Counter((str(r["method"]), str(r["path"])) for r in _inside()).items()
        if count > 1
    ]
    assert duplicated == []


def test_routes_without_a_scope_helper_are_pinned_by_route() -> None:
    """The 21 route-capability-only routes call no scope helper (S0 finding F-1): rule 1's call-site
    pin cannot see them, so the route inventory carries them. S4b migrated all 21, so none is pending
    and the manifest's pinned set is exactly S4b's. The eight early-commit engine routes are still
    pending."""
    for route in ROUTE_CAPABILITY_ONLY:
        assert route not in R01_PENDING_ROUTES, route
        assert route in R01_FINALIZED_ROUTES, route
    assert ROUTE_CAPABILITY_ONLY == S4B_ROUTES
    assert not (ENGINE_EARLY_COMMIT - E1_ROUTES - E2_ROUTES - E3_ROUTES - E4_ROUTES)
    for route in (
        E1_ROUTES | E2_ROUTES | E3_ROUTES | E4_ROUTES
    ):  # R01 E1, E2, E3 and E4: migrated, no longer pending
        assert route not in R01_PENDING_ROUTES and route in R01_FINALIZED_ROUTES, route
    assert (
        len(ROUTE_CAPABILITY_ONLY) == 22
    )  # 21 + P15-C20-S01-T01 canonical temporary-hit-points route
    assert len(ENGINE_EARLY_COMMIT) == 8


def test_pending_routes_are_not_presented_as_protected() -> None:
    """The only thing a route's presence in `R01_PENDING_ROUTES` says is that it is unmigrated."""
    end = "/campaigns/{campaign_id}/memberships/{campaign_membership_id}/end"  # S5-E3: migrated
    assert route_is_pending("POST", end) is False
    resource_grants = "/campaigns/{campaign_id}/resource-grants"  # S5-E4: migrated
    assert route_is_pending("POST", resource_grants) is False
    groups = "/campaigns/{campaign_id}/access-groups"  # S5-E5: migrated
    delegations = "/campaigns/{campaign_id}/reveal-delegations"  # S5-E6: migrated
    synthesis = (
        "/campaigns/{campaign_id}/reference-corpus/query"  # R01 E4: migrated, nothing is pending
    )
    assert route_is_pending("POST", groups) is False
    assert route_is_pending("POST", delegations) is False
    assert route_is_pending("POST", synthesis) is False
    assert route_is_pending("post", synthesis) is False
    assert route_is_pending("POST", "/campaigns/{campaign_id}/events") is False  # S4b
    assert route_is_pending("POST", "/admin/accounts") is False  # outside R01's bound
    assert ("POST", end) in R01_FINALIZED_ROUTES
    assert ("POST", resource_grants) in R01_FINALIZED_ROUTES
    assert ("POST", groups) in R01_FINALIZED_ROUTES
    assert ("POST", delegations) in R01_FINALIZED_ROUTES
    assert ("POST", synthesis) in R01_FINALIZED_ROUTES
    assert (
        dict(R01_PENDING_ROUTES) == {}
    )  # the production pending set is empty; the mechanism is covered by
    # tests/unit/test_r01_e4_route_shape.py and the plan-guard module through a TEST-ONLY pending route
    assert route_is_pending("POST", "/campaigns/{campaign_id}/ownership-transfer") is False  # S5-E2


def test_every_campaign_scoped_write_route_is_inside_r01s_bound() -> None:
    """A write route with `{campaign_id}` in its path has a family; none is silently outside."""
    outside = [
        r["path"]
        for r in _manifest()
        if r["family"] == OUTSIDE_R01 and "{campaign_id}" in str(r["path"])
    ]
    assert outside == []


def test_an_unclassified_route_fails_closed() -> None:
    """A new write route that is neither listed nor finalized cannot open a plan."""
    assert UnclassifiedRouteError.__mro__[1] is RuntimeError


def test_a_planned_exclusion_route_fails_closed_in_plan_lookup_and_is_not_pending() -> None:
    """S5-F bookkeeping: a world route opens no campaign plan (the lookup raises before it touches the connection),
    is not reported pending, and is neither pending nor finalized. It is not migrated or accepted."""
    import uuid
    from typing import Any, cast

    import pytest

    from dnd_ai.api.r01_route_plans import (
        ExcludedRouteError,
        UnclassifiedRouteError,
        begin_route_plan,
    )

    assert len(R01_EXCLUDED_WORLD_ROUTES) == 5
    for method, path in R01_EXCLUDED_WORLD_ROUTES:
        assert route_is_pending(method, path) is False
        assert (method, path) not in R01_FINALIZED_ROUTES
        with pytest.raises(ExcludedRouteError):
            begin_route_plan(
                cast(Any, None),
                method=method,
                route_path=path,
                actor_user_id=uuid.uuid4(),
                campaign_id=uuid.uuid4(),
            )
    assert issubclass(ExcludedRouteError, UnclassifiedRouteError)
