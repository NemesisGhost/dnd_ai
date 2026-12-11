"""The Phase 15 route manifest: every operation of the application, classified.

`classify(app)` walks the application's OpenAPI document and puts every (method, template)
into exactly one class:

- `gm` — a route that needs a campaign capability a plain member does not hold. `canon.edit`
  is the GM authoring and operating capability; `access.manage` is campaign access
  administration. A member without the capability is refused (403), an outsider finds nothing
  (404), and no Foundry device or machine principal gets through.
- `member_read` — a read open to every campaign member (`campaign.view`) whose content is
  filtered for the player; the guard shows it is *not* refused to a player and not found by an
  outsider.
- `world` — a world-scoped authoring route (the caller needs authority over the world, not a
  campaign membership).
- `controller` — a route whose authority is a live control assignment of the named character, not a
  campaign capability (P15-C12: the controller edit of the campaign player profile). It is guarded
  like `gm`, except that a member without that authority gets the generic 404 (C12 plan §2.2 and
  RC-3), byte-identical to a missing campaign for an outsider; no Foundry device, machine principal
  or anonymous caller gets through.
- `out_of_scope` — public, authentication, account, device, platform-level or non-Phase-15
  routes, each with the reason. They are deliberately not swept into the GM guard.

A route that matches no rule fails `test_every_route_is_classified`, so a route added later
cannot silently escape the guard. `PHASE15` marks the families Phase 15 added or completed.
"""

import re
from dataclasses import dataclass

CAMPAIGN = "/campaigns/{campaign_id}"

# Families: (segment after the campaign id) -> (family, capability, introduced or completed in Phase 15)
_GM_FAMILIES: dict[str, tuple[str, str, bool]] = {
    "authoring": (
        "authoring (world content, characters, builds, dungeons, relationships, routes, NPC portrayal, item definitions, items, encounter preparation, sources)",
        "canon.edit",
        True,
    ),
    "clock": ("campaign clock", "canon.edit", True),
    "world-times": ("world-time points", "canon.edit", True),
    "calendars": ("calendars", "canon.edit", True),
    "parties": ("parties, party membership, party inventory", "canon.edit", True),
    "sessions": ("session definition, participation, start, end, log", "canon.edit", True),
    "events": ("events and corrections", "canon.edit", True),
    "quests": ("quest runtime and progress", "canon.edit", True),
    "knowledge": ("knowledge runtime and audience", "canon.edit", True),
    "dungeon-areas": ("dungeon state", "canon.edit", True),
    "organizations": ("organization state", "canon.edit", True),
    "relationships": ("relationship kernel", "canon.edit", True),
    "items": ("item instances, custody, operations", "canon.edit", True),
    "encounters": ("encounter preparation and operation", "canon.edit", True),
    "sources": ("sources", "canon.edit", True),
    "entities": ("lifecycle, publication, provenance, revisions", "canon.edit", True),
    "review-queue": ("review queue", "canon.edit", True),
    "travel": ("routes and travel", "canon.edit", True),
    "characters": ("character state operations", "canon.edit", False),
    "checks": ("check resolution", "canon.edit", False),
    "interactions": ("interactions", "canon.edit", False),
    "invitations": ("campaign invitations", "access.manage", False),
    "memberships": ("memberships and roles", "access.manage", False),
    "ownership-transfer": ("campaign ownership transfer", "access.manage", False),
    "reveal-delegations": ("character reveal delegation", "access.manage", False),
    # P15-C11-S02-T01: revoke a control assignment (the assign and replace routes sit under `characters`); the
    # operation authority is the built-in owner or `gm` (`character.assign_control`), never a stored capability
    "control-assignments": ("control assignment revoke", "character.assign_control", True),
    # P15-C11-S02-T02: delegate and revoke `character.assign_control` to an assistant GM, and read the delegations; the
    # operation authority is the built-in owner or `gm` (a delegated holder is refused), never a stored capability
    "assign-control-delegations": ("assign-control delegation", "character.assign_control", True),
    "character-relationships": ("character-relationship administration", "access.manage", True),
    "resource-grants": ("resource grants", "access.manage", False),
    "access-groups": ("access groups", "access.manage", False),
    "access-group-memberships": ("access-group membership", "access.manage", False),
    # P15-C20-S02-T02: designate and end a self-manageable condition (campaign `canon.edit`, OD-10); the list is a member
    # read (below). Classified in P15-C20-S03-T02: S02 added the routes without a family, which failed this manifest.
    "self-manageable-conditions": ("self-manageable condition designation", "canon.edit", True),
    "access-overview": ("access overview", "access.manage", False),
    "eligible-accounts": ("eligible-account lookup", "access.manage", False),
    "members": ("member access preview", "access.manage", False),
    "audit-history": ("audit history (privacy-redacted)", "access.manage", True),
    "foundry": ("Foundry pairing administration", "access.manage", False),
    "integration": ("integration administration", "canon.edit", False),
    "update": ("campaign administration", "canon.edit", False),
    "archive": ("campaign administration", "canon.edit", False),
    "reactivate": ("campaign administration", "canon.edit", False),
    "settings": ("campaign administration", "canon.edit", False),
}

_PUBLIC_PROFILE = f"{CAMPAIGN}/characters/{{character_id}}/public-profile"
_PUBLIC_PROFILE_FAMILY = (
    "character public profile (draft save, legacy copy, release)",
    "canon.edit (draft save, legacy copy); character.reveal (release)",
    True,
)

_REVELATIONS = f"{CAMPAIGN}/characters/{{character_id}}/revelations"
_REVELATIONS_FAMILY = (
    "character revelation (create, revoke)",
    "character.reveal",
    True,
)

# P15-C12-S01-T02: the controller edit of the campaign player profile (exact route). Authority is a live
# control assignment of the named character (`character.edit_player_profile`, resolved only from the
# assignment); a caller who fails the read rule, a plain player included, gets the generic 404.
CONTROLLER_PROFILE_EDIT = ("POST", f"{CAMPAIGN}/characters/{{character_id}}/player-profile")
# P15-C20: the nine controller mechanical intents (S01 hit points, S02 resources and conditions, S03 items). Authority
# is a live control assignment conferring `character.edit_mechanical_state` on the allow-listed operation; a member who
# cannot discover the character gets the generic 404. Classified in P15-C20-S03-T02: S01 and S02 left their routes in
# the `characters` GM family, whose 403 expectation does not hold for them.
_C20_CONTROLLER = f"{CAMPAIGN}/characters/{{character_id}}/controller"
C20_CONTROLLER_ROUTES: frozenset[tuple[str, str]] = frozenset(
    {
        ("POST", f"{_C20_CONTROLLER}/hit-points"),
        ("POST", f"{_C20_CONTROLLER}/temporary-hit-points"),
        ("POST", f"{_C20_CONTROLLER}/resources"),
        ("POST", f"{_C20_CONTROLLER}/conditions"),
        ("POST", f"{_C20_CONTROLLER}/conditions/{{condition_id}}/remove"),
        ("POST", f"{_C20_CONTROLLER}/items/{{item_instance_id}}/equip"),
        ("POST", f"{_C20_CONTROLLER}/items/{{item_instance_id}}/unequip"),
        ("POST", f"{_C20_CONTROLLER}/items/{{item_instance_id}}/attune"),
        ("POST", f"{_C20_CONTROLLER}/items/{{item_instance_id}}/end-attunement"),
    }
)
_CONTROLLER_ROUTES: dict[tuple[str, str], tuple[str, str, bool]] = {
    CONTROLLER_PROFILE_EDIT: (
        "controller player-profile edit",
        "character.edit_player_profile (live control assignment)",
        True,
    ),
    **dict.fromkeys(
        C20_CONTROLLER_ROUTES,
        (
            "controller mechanical intent",
            "character.edit_mechanical_state (live control assignment, allow-listed operation)",
            True,
        ),
    ),
}

# P15-C13-S02-T02: read, grant and revoke player-character authoring delegations. GM routes (`canon.edit` on the route
# campaign; grant and revoke also need `world.canon.review`, and a grant the matching world capability), classified
# explicitly so they are not counted as the pre-Phase-15 `characters` family.
_DELEGATIONS = CAMPAIGN + "/characters/{character_id}/authoring-delegations"
AUTHORING_DELEGATION_ROUTES: dict[tuple[str, str], tuple[str, str, bool]] = {
    ("GET", _DELEGATIONS): ("authoring delegation", "canon.edit", True),
    ("POST", _DELEGATIONS): ("authoring delegation", "canon.edit + world.canon.review", True),
    ("POST", _DELEGATIONS + "/{character_authoring_delegation_id}/revoke"): (
        "authoring delegation",
        "canon.edit + world.canon.review",
        True,
    ),
}

# Reads open to every member: each is player-safe (content is filtered for the caller).
_MEMBER_READS = frozenset(
    {
        f"{CAMPAIGN}/characters/{{character_id}}",
        f"{CAMPAIGN}/characters/{{character_id}}/inventory",
        f"{CAMPAIGN}/characters/{{character_id}}/parties",
        # P03-A A5a: the GM reads of the campaign player profile. The route filter is
        # `campaign.view`; the read rule is in the query, and a non-reader gets the generic 404.
        f"{CAMPAIGN}/characters/{{character_id}}/player-profile",
        f"{CAMPAIGN}/characters/{{character_id}}/player-profile/versions/{{profile_row_version}}",
        f"{CAMPAIGN}/characters/{{character_id}}/public-profile",
        f"{CAMPAIGN}/characters/{{character_id}}/public-profile/releases/{{version_number}}",
        f"{CAMPAIGN}/characters/{{character_id}}/relationships",
        f"{CAMPAIGN}/characters/{{character_id}}/revelations",
        f"{CAMPAIGN}/characters/{{character_id}}/sheet",
        f"{CAMPAIGN}/clock",
        f"{CAMPAIGN}/dungeon-areas/{{dungeon_area_id}}",
        f"{CAMPAIGN}/encounters/{{encounter_id}}",
        f"{CAMPAIGN}/knowledge",
        f"{CAMPAIGN}/knowledge/{{knowledge_item_id}}",
        f"{CAMPAIGN}/organizations/{{organization_id}}",
        f"{CAMPAIGN}/organizations/{{organization_id}}/members",
        f"{CAMPAIGN}/parties",
        f"{CAMPAIGN}/parties/{{party_id}}",
        f"{CAMPAIGN}/parties/{{party_id}}/roster",
        f"{CAMPAIGN}/quests",
        f"{CAMPAIGN}/quests/{{quest_id}}",
        f"{CAMPAIGN}/relationships/{{relationship_id}}",
        f"{CAMPAIGN}/sessions",
        f"{CAMPAIGN}/sessions/{{session_id}}",
        f"{CAMPAIGN}/summary",
        # P15-C20-S02-T02: the campaign's current designations (`campaign.view`; rules reference data only)
        f"{CAMPAIGN}/self-manageable-conditions",
    }
)
# Everything under /world/ is the world explorer: player-safe reads.
_WORLD_EXPLORER = re.compile(r"^/campaigns/\{campaign_id\}/world/")

# Routes a paired Foundry device is allowed to use (documented scopes); the GM guard excludes
# them from the "no Foundry device" check, never from the player/outsider checks.
FOUNDRY_PERMITTED = frozenset(
    {
        ("POST", f"{CAMPAIGN}/integration/foundry/combat-sync"),
    }
)

_WORLD_ROUTES = frozenset(
    {
        ("GET", "/worlds/{world_id}/calendars"),
        ("POST", "/worlds/{world_id}/calendars"),
    }
)

_OUT_OF_SCOPE: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"^/(healthz|readyz)$"), "health probes (public)"),
    (re.compile(r"^/rulesets$"), "ruleset catalogue (any signed-in user)"),
    (re.compile(r"^/auth/"), "authentication and the caller's own session and preferences"),
    (re.compile(r"^/admin/accounts"), "platform administration (Phase 13), own guard"),
    (re.compile(r"^/campaign-invitations/"), "invitation acceptance and onboarding (token holder)"),
    (re.compile(r"^/foundry/"), "Foundry device pairing and tokens (own principal)"),
    (re.compile(r"^/worlds(/|$)"), "world and timeline administration (Phase 14), own tests"),
    (re.compile(r"^/campaigns$"), "campaign creation (world authority), own tests"),
    (re.compile(r"^/campaigns/archived$"), "the caller's own archived campaigns"),
    (
        re.compile(r"^/campaigns/\{campaign_id\}/(ai|reference-corpus)/"),
        "AI orchestration and the reference corpus (Phase 12): member-level routes with "
        "their own capability checks and tests",
    ),
    (
        re.compile(
            r"^/campaigns/\{campaign_id\}/integration/external-systems/\{external_system_id\}/sync-state$"
        ),
        "integration sync-state view (Phase 11, `campaign.view`): own tests",
    ),
    (
        re.compile(r"^/campaigns/\{campaign_id\}/foundry/pairing-codes$"),
        "Foundry pairing-code issue: a member pairs their own device (own tests)",
    ),
]


@dataclass(frozen=True)
class Entry:
    method: str
    template: str
    klass: str  # gm | controller | member_read | world | out_of_scope
    family: str
    capability: str
    phase15: bool
    mutating: bool

    @property
    def insufficient_authority(self) -> int:
        """What a caller without the authority sees: a campaign member without the capability is
        refused (403); a world non-member, a member who does not control the character and an
        outsider find nothing (404)."""
        return 404 if self.klass in ("world", "controller") else 403


def classify(openapi_paths: dict) -> tuple[list[Entry], list[tuple[str, str]]]:
    """`(entries, unclassified)` for every get/post/put/patch/delete operation."""
    entries: list[Entry] = []
    unclassified: list[tuple[str, str]] = []
    for template, operations in sorted(openapi_paths.items()):
        for method in sorted(
            m for m in operations if m in ("get", "post", "put", "patch", "delete")
        ):
            method_name = method.upper()
            mutating = method_name != "GET"
            if (method_name, template) in _WORLD_ROUTES:
                entries.append(
                    Entry(
                        method_name,
                        template,
                        "world",
                        "calendars (world authoring)",
                        "world authority",
                        True,
                        mutating,
                    )
                )
                continue
            reason = next((why for rx, why in _OUT_OF_SCOPE if rx.match(template)), None)
            if reason is not None:
                entries.append(
                    Entry(method_name, template, "out_of_scope", reason, "-", False, mutating)
                )
                continue
            if not template.startswith(CAMPAIGN + "/"):
                unclassified.append((method_name, template))
                continue
            controller = _CONTROLLER_ROUTES.get((method_name, template))
            if controller is not None:
                name, capability, phase15 = controller
                entries.append(
                    Entry(method_name, template, "controller", name, capability, phase15, mutating)
                )
                continue
            delegation = AUTHORING_DELEGATION_ROUTES.get((method_name, template))
            if delegation is not None:
                name, capability, phase15 = delegation
                entries.append(
                    Entry(method_name, template, "gm", name, capability, phase15, mutating)
                )
                continue
            if method_name == "GET" and (
                template in _MEMBER_READS or _WORLD_EXPLORER.match(template)
            ):
                entries.append(
                    Entry(
                        method_name,
                        template,
                        "member_read",
                        "player-safe read",
                        "campaign.view",
                        True,
                        False,
                    )
                )
                continue
            segment = template[len(CAMPAIGN) + 1 :].split("/", 1)[0]
            family = _GM_FAMILIES.get(segment)
            if template.startswith(_PUBLIC_PROFILE):
                # The draft save (role `canon.edit`) and the release (`character.reveal`); the two
                # reads above are member reads that a player gets a non-disclosing 404 from.
                family = _PUBLIC_PROFILE_FAMILY
            if template.startswith(_REVELATIONS):
                # Create and revoke (`character.reveal`); the list is a member read that a
                # player gets a non-disclosing 404 from.
                family = _REVELATIONS_FAMILY
            if family is None:
                unclassified.append((method_name, template))
                continue
            name, capability, phase15 = family
            entries.append(Entry(method_name, template, "gm", name, capability, phase15, mutating))
    return entries, unclassified
