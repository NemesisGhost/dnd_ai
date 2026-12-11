"""Audience-filtered character query endpoint.

Exposes
`dnd_ai.queries.character.get_character_view` over HTTP as
`GET /campaigns/{campaign_id}/characters/{character_id}`, on the same
already-delivered OIDC authentication, transaction management, and access
resolution every other router uses.

Authorization: requires the `campaign.view` role capability in the target
campaign (the same base gate `dnd_ai.api.dungeon` uses), then a second,
resource-scoped decision specific to this endpoint: how much detail about
*this* character the caller may see. `dnd_ai.api.access.
resolve_character_view_tier` returns `True` (full mechanical detail — hit
points, conditions, resources, current location, and — Phase 11 workstream
5 — the active encounter this character currently participates in, if
any) for a caller holding
`canon.edit` (a GM) or `character.view_full` for this exact `character_id`,
`False` (name/species/size only) for one holding only `character.
view_summary`, and raises a fixed, non-disclosing 404 for a caller holding
neither — identical to a nonexistent character, so a caller can never learn
whether a character they have no relationship to even exists. This mirrors
`dnd_ai.api.dungeon`'s GM/party-perspective split: a capability tier
decided from the resolved `AccessContext`, not a query parameter, and never
downgraded by a caller simply omitting one.

Ahead of that tier decision both routes apply one coarser gate: an
entity-targeted `campaign.view` `security.resource_grants` **deny** for
this exact `character_id` (its own `core.entities.entity_id` under
class-table inheritance) removes the character — and its inventory
subresource — entirely, raising the same fixed, non-disclosing 404 a
nonexistent character produces. This keeps these reused detail routes in
agreement with the Phase 13D World Explorer search
(`dnd_ai.api.world_explorer`), which excludes a `campaign.view`-denied
`entity_id` in SQL before pagination, so a resource hidden from browse can
never still be opened by its retained URL (the disclosure class the
quest-detail route was hardened against — docs/api/READ_API.md
§4.2, §10.8). The character-view tier remains a separate, finer decision:
it downgrades or withholds detail for callers who *are* otherwise
entitled, and is unchanged.

Cross-campaign/world character ownership: `character.characters` carries no
`campaign_id` at all (world-scoped, like the dungeon/item/quest/
relationship domains) — `get_character_view` itself asserts the
character's own `core.entities.world_id` matches the caller's
resolved-timeline world (`dnd_ai.api._shared.timeline_world_id`, never
caller-supplied) before returning anything, raising
`CharacterNotFoundError` (a fixed, non-disclosing 404) identically for a
nonexistent character or one in a different world.

This is a read: no idempotency key, no `audit.change_log` row (a routine,
already-authorized character read is not "sensitive" in that table's
documented sense — see `dnd_ai.api.dungeon`'s identical reasoning) and no
mutation of any kind.

Phase 10 workstream 16 added a sub-resource:
`GET /campaigns/{campaign_id}/characters/{character_id}/inventory`
(`dnd_ai.queries.inventory.get_inventory_view`). It requires the *full*
character-view tier for `character_id`, or (CP-6 / DR-2) the narrower
`character.view_inventory`, which reads the same list through the restricted
`inventory_only` projection (`RestrictedInventoryItemResponse`). Both are decided by
`dnd_ai.api.access.resolve_character_inventory_access`, which `sections.inventory` also uses. The
summary tier alone is unauthorized here, with the same
`CharacterViewNotAuthorizedError` fixed 404 as "neither capability held". A caller holding `canon.edit` for this exact
`character_id` (`access.has_capability(..., character_id=character_id)` —
never checked without a target, which would skip any character-scoped
`security.resource_grants` deny and let a role-derived GM bypass an
explicit, targeted restriction; see `dnd_ai.api.access.
resolve_character_view_tier`'s own docstring for the identical reasoning
its own `canon.edit` check already follows) additionally sees every item's
hidden mechanical properties regardless of identification state — see
`dnd_ai.queries.inventory`'s own docstring for why identification is
otherwise resolved only from the holder's own perspective, never an
arbitrary caller-supplied knower.

Phase 13D added a third sub-resource:
`GET /campaigns/{campaign_id}/characters/{character_id}/sheet`
(`dnd_ai.queries.character_sheet.get_character_sheet_view`). This closes the
documented backend gap (docs/api/READ_API.md) blocking the
portal's Character workspace Sheet panel (docs/reference/portal-behavior.md §5.5): the
existing `GET .../characters/{character_id}` response deliberately stays
Overview/Current-State-shaped (unchanged by this addition, for backward
compatibility, and because it is also part of the bounded Foundry-facing
surface — see `_ENCOUNTER_READ_SCOPE` above) rather than growing a large
nested mechanical-build payload onto it. The sheet route applies the same coarser entity-targeted `campaign.view`
deny gate described above before anything else — indistinguishable from a
nonexistent character even for a caller who separately holds `canon.edit`
or `character.view_full` — then requires the same
*full* character-view tier `get_character_inventory_endpoint` requires
(`resolve_character_view_tier` returning `False` is insufficient here too,
for the identical reason: a full mechanical build is not summary-shaped
data), reusing `resolve_character_view_tier` rather than any new
authorization path, and — like inventory — does not opt into Foundry
access (`allow_foundry_access` omitted): it is portal-only until a
documented requirement demands otherwise. See `dnd_ai.queries.
character_sheet`'s own docstring for the active-build resolution rule
(the route campaign's `campaign.campaign_character_state.character_build_id` only, never a
caller input, another campaign's or a legacy row, branch ancestry, the newest build, or a guess) and `docs/
docs/api/CHARACTER_SHEET.md` for the full response contract, raw-
vs-derived field policy, and known data-model limitations.

A fourth sub-resource, `GET /campaigns/{campaign_id}/characters/{character_id}/relationships`
(`dnd_ai.queries.character_relationships`), backs the character page's player-facing, read-only
Relationships section. It passes exactly the gates the character read passes (`campaign.view`, the
entity-targeted `campaign.view` deny, published, and either character-view tier — the summary tier
is enough), then always returns the *reader* projection, even for a caller who can edit canon:
active relationships whose subtype is public, whose every participant is discoverable by this
caller, with counterpart names, role labels, the period status against the effective campaign
clock and only the campaign-visible typed fields. `description`, treaty terms, participant notes,
perspectives and every stance/tone/interpretation field are never selected. A relationship that
is hidden for any reason leaves no trace (no count, no placeholder). No client-supplied party,
perspective, world or timeline is read. Editors manage relationships through the authoring routes.
"""

import uuid
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import Connection, text

from dnd_ai.domain.access import AccessContext
from dnd_ai.domain.controller_operations import controller_operations_for
from dnd_ai.domain.public_profiles import may_read_released_profile
from dnd_ai.queries.character import (
    UNFILTERED_ENCOUNTER_READER,
    EncounterReader,
    get_character_view,
)
from dnd_ai.queries.character_public_profile import (
    ReleasedProfile,
    ReleasedValue,
    read_public_character,
    read_released_profile,
)
from dnd_ai.queries.character_relationships import list_character_relationships_for_reader
from dnd_ai.queries.character_sheet import get_character_sheet_view
from dnd_ai.queries.encounter import EncounterAudience
from dnd_ai.queries.entity_lifecycle import (
    get_entity_status_summary,
    lifecycle_hidden_entity_ids,
)
from dnd_ai.queries.inventory import get_inventory_view, restrict_inventory_view
from dnd_ai.queries.parties import list_character_parties
from dnd_ai.queries.party_membership_period import resolve_membership_clock
from dnd_ai.queries.pc_visibility import build_pc_gate, gated_entity_names

from ._shared import timeline_world_id
from .access import (
    CharacterDetailTier,
    CharacterViewNotAuthorizedError,
    RecordAuthoringResponse,
    can_open_participant,
    is_foundry_access,
    record_authoring_response,
    require_campaign_capability,
    resolve_character_detail_tier,
    resolve_character_inventory_access,
    resolve_character_view_tier,
)
from .deps import get_connection
from .errors import NotFoundError
from .world_explorer import resolve_world_entity_visibility

router = APIRouter(tags=["characters"])

# The base campaign-membership gate — the same capability
# dnd_ai.api.dungeon requires for its own read endpoint.
_CHARACTER_VIEW_CAPABILITY = "campaign.view"

# The Foundry scope (dnd_ai.domain.foundry_pairing.FOUNDRY_SCOPES) get_
# character_endpoint requires from a paired-device credential — the
# "current location or encounter" read this route closes the exit
# criterion for (see its own comment below), matching FOUNDRY_SCOPES'
# documented "encounter/current-state reads" bundling.
_ENCOUNTER_READ_SCOPE = "encounter_read"

# canon.edit also unlocks every item's hidden properties regardless of the
# holder's own identification state — see this module's docstring.
_CHARACTER_MANAGE_CAPABILITY = "canon.edit"


# ---------------------------------------------------------------------------
# Response contracts
# ---------------------------------------------------------------------------


class CharacterConditionResponse(BaseModel):
    condition_id: uuid.UUID
    condition_code: str
    source_description: str | None


class CharacterResourceResponse(BaseModel):
    resource_definition_id: uuid.UUID
    resource_code: str
    current_amount: int
    maximum_amount: int


class CharacterSectionsResponse(BaseModel):
    """Which of the character's reader sections the caller may open, decided by the server with the
    same checks as the endpoint behind each one. They only decide which links the portal offers:
    every section endpoint still authorizes its own request, and a section reported `False` here
    answers the same fixed 404/403 it always did."""

    details: bool
    sheet: bool
    relationships: bool
    inventory: bool
    parties: bool
    # Whether the response carries the released public profile (A4). True at the public tier; at
    # the summary and full tiers true when a release exists and the caller may read it (D11, D12).
    public_profile: bool = False


class CharacterIdentityValueResponse(BaseModel):
    """A published species or size: the snapshot's own code and label, never a database id."""

    code: str
    label: str


class CharacterPublicProfileResponse(BaseModel):
    """The latest release of this campaign, as audiences were told it (P03-A A4, plan section
    12.3). An explicit allowlist: content only. Withheld at every tier: the release id and version,
    `released_at`, the releaser, the authority source, the release note, field origins, the draft
    version, the snapshotted species id and the identity row version."""

    summary: str | None
    appearance: str | None
    background: str | None
    species: CharacterIdentityValueResponse | None
    size: CharacterIdentityValueResponse | None


class PublicCharacterResponse(BaseModel):
    """The public-profile tier of the character detail: what a revelation confers. An explicit
    allowlist, deliberately not a subclass of `CharacterResponse`, so a field added there is never
    inherited here. Withheld: authoring, canon and lifecycle status, the live species and size,
    every hit-point, death-save and exhaustion field, the current location, the active encounter,
    conditions and resources."""

    view_tier: Literal["public_profile"]
    character_id: uuid.UUID
    name: str  # the canonical name (D5-c)
    character_kind: Literal["npc", "player_character", "character"]
    sections: CharacterSectionsResponse
    public_profile: CharacterPublicProfileResponse


class CharacterResponse(BaseModel):
    # `summary` or `full`: which tier of detail this body is (A4). The public tier is the distinct
    # `PublicCharacterResponse`.
    view_tier: Literal["summary", "full"]
    # The latest release of this campaign, for a reader who may read it (D11), else None.
    public_profile: CharacterPublicProfileResponse | None = None
    # What the caller may do to this character's definition, resolved by the server (an NPC is
    # shared world canon; player-character identity is campaign-originated).
    authoring: RecordAuthoringResponse
    sections: CharacterSectionsResponse
    character_id: uuid.UUID
    name: str
    # `npc`, `player_character`, or `character` (a bare character row). Not new
    # disclosure: the World search card already returns the entity type to anyone
    # who may discover the character.
    character_kind: Literal["npc", "player_character", "character"]
    # Where the record stands (the same two fields every World Explorer detail carries). It is
    # what lets a runtime panel say whether this character takes new events without reading the
    # world's private lifecycle view; the read is already limited to characters the caller may see
    # (`_require_published_character`).
    canon_status: str
    lifecycle_status: str
    species_code: str
    size_category: str
    # None on every field below when the caller was authorized only for
    # the summary tier (dnd_ai.api.access.resolve_character_view_tier).
    current_hit_points: int | None
    maximum_hit_points: int | None
    temporary_hit_points: int | None
    exhaustion_level: int | None
    death_save_successes: int | None
    death_save_failures: int | None
    current_location_id: uuid.UUID | None
    # Phase 11 workstream 5 — see dnd_ai.queries.character's own docstring
    # for why this is a plain id, not the encounter's own content.
    active_encounter_id: uuid.UUID | None
    conditions: list[CharacterConditionResponse] | None
    resources: list[CharacterResourceResponse] | None
    # P15-C20-S01-T02 (plan §3.1): the controller operations the caller may use on this character in this campaign,
    # resolved by the server from the caller's own in-effect control assignment, the allow-list and grant denies:
    # sorted codes, `[]` when none. Never inferred from roles or relationship labels, never another player's rights,
    # and absent from the public tier (`PublicCharacterResponse`).
    controller_operations: list[str] = []


class InventoryItemResponse(BaseModel):
    item_instance_id: uuid.UUID
    display_name: str
    item_category_code: str
    rarity: str
    quantity: int
    condition_percentage: int | None
    charges_current: int | None
    charges_maximum: int | None
    is_equipped: bool
    is_destroyed: bool
    # Whether the holder is attuned (an open `campaign.campaign_item_attunements` row in this campaign).
    is_attuned: bool = False
    owner_entity_id: uuid.UUID | None
    identification_level: str
    # None unless identification_level allows it (or the caller holds
    # canon.edit) — see dnd_ai.queries.inventory's own docstring.
    properties: dict[str, Any] | None
    # The instance's own name, and the item's optimistic token (the last event seen).
    name: str = ""
    last_event_id: uuid.UUID | None = None
    # The shared ownership token (`null` with no owner row); not part of the inventory-only allowlist.
    ownership_last_event_id: uuid.UUID | None = None
    # Whether the definition requires attunement (P15-C20-S03-T02, C20-R13): the value for a GM or once the holder has
    # fully identified the item, otherwise `null`. A hidden property, so not part of the inventory-only allowlist.
    requires_attunement: bool | None = None


class RestrictedInventoryItemResponse(BaseModel):
    """The `inventory_only` row (CP-6 / DR-2): an explicit allowlist, deliberately not a subclass or
    reuse of `InventoryItemResponse`, so a field added there is never inherited here. Withheld:
    condition, charges, the optimistic token, publication state and the owner's entity id."""

    item_instance_id: uuid.UUID
    name: str
    display_name: str
    item_category_code: str
    rarity: str
    quantity: int
    is_equipped: bool
    is_destroyed: bool
    is_attuned: bool
    # `holder` (the character owns it), `other` (carried but owned by someone else), or `none`.
    ownership: Literal["holder", "other", "none"]
    identification_level: str
    properties: dict[str, Any] | None


class CharacterSheetClassLevelResponse(BaseModel):
    class_id: uuid.UUID
    class_code: str
    class_display_name: str
    level: int
    hit_die: int
    subclass_id: uuid.UUID | None
    subclass_code: str | None
    subclass_display_name: str | None


class CharacterSheetAbilityScoreResponse(BaseModel):
    ability_id: uuid.UUID
    ability_code: str
    ability_display_name: str
    score: int
    # None only for an unsupported (non-dnd5e) ruleset — see dnd_ai.queries.
    # character_sheet's own docstring.
    modifier: int | None


class CharacterSheetSkillResponse(BaseModel):
    skill_id: uuid.UUID
    code: str
    display_name: str
    governing_ability_code: str
    # None if the build has no character_ability_scores row for the
    # governing ability, or the ruleset is unsupported.
    governing_ability_modifier: int | None
    is_proficient: bool
    is_expertise: bool
    bonus: int | None
    passive_score: int | None


class CharacterSheetSavingThrowResponse(BaseModel):
    ability_id: uuid.UUID
    ability_code: str
    ability_display_name: str
    ability_modifier: int | None
    is_proficient: bool
    bonus: int | None


class CharacterSheetProficiencyResponse(BaseModel):
    proficiency_type_code: str
    proficiency_type_display_name: str
    target_label: str
    is_expertise: bool


class CharacterSheetFeatureResponse(BaseModel):
    feature_id: uuid.UUID
    code: str
    display_name: str
    description: str | None
    granted_at_level: int | None
    # "class" | "subclass" | "species" | "other" — see dnd_ai.queries.
    # character_sheet.FeatureView's own docstring.
    source_category: str


class CharacterSheetSpellResponse(BaseModel):
    spell_id: uuid.UUID
    code: str
    display_name: str
    level: int
    school: str | None
    casting_time: str | None
    range: str | None
    duration: str | None
    description: str | None
    damage_type_code: str | None
    damage_type_display_name: str | None
    # Independent associations — never require is_prepared to imply
    # is_known (see dnd_ai.queries.character_sheet's own docstring).
    is_known: bool
    is_prepared: bool


class CharacterSheetSpellcastingProfileResponse(BaseModel):
    character_spellcasting_profile_id: uuid.UUID
    class_id: uuid.UUID | None
    class_code: str | None
    class_display_name: str | None
    spellcasting_ability_id: uuid.UUID
    spellcasting_ability_code: str
    spellcasting_ability_display_name: str
    spellcasting_ability_modifier: int | None
    spell_attack_bonus: int | None
    spell_save_dc: int | None
    spells: list[CharacterSheetSpellResponse]


class CharacterSheetLanguageResponse(BaseModel):
    language_id: uuid.UUID
    code: str
    display_name: str


class CharacterSheetSenseResponse(BaseModel):
    sense_type: str
    range_feet: int


class CharacterSheetMovementResponse(BaseModel):
    movement_type: str
    speed_feet: int


class CharacterSheetResponse(BaseModel):
    character_id: uuid.UUID
    name: str
    character_kind: Literal["npc", "player_character", "character"]
    species_code: str
    species_display_name: str
    size_category: str
    # None/empty below when the character has no active build in the route
    # campaign (no campaign_character_state row, or no usable build in it)
    # — a legitimate, successful "no active build" result, not an error.
    # See dnd_ai.queries.character_sheet's own docstring.
    character_build_id: uuid.UUID | None
    build_label: str | None
    ruleset_code: str | None
    ruleset_display_name: str | None
    ruleset_version_id: uuid.UUID | None
    ruleset_version_label: str | None
    total_level: int
    proficiency_bonus: int | None
    class_levels: list[CharacterSheetClassLevelResponse]
    ability_scores: list[CharacterSheetAbilityScoreResponse]
    skills: list[CharacterSheetSkillResponse]
    saving_throws: list[CharacterSheetSavingThrowResponse]
    other_proficiencies: list[CharacterSheetProficiencyResponse]
    features: list[CharacterSheetFeatureResponse]
    spellcasting_profiles: list[CharacterSheetSpellcastingProfileResponse]
    # Character-level, not build-owned — populated regardless of whether an
    # active build exists. See dnd_ai.queries.character_sheet's own
    # docstring.
    languages: list[CharacterSheetLanguageResponse]
    senses: list[CharacterSheetSenseResponse]
    movements: list[CharacterSheetMovementResponse]


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


def _confirm_visible_character(
    connection: Connection, access: AccessContext, character_id: uuid.UUID
) -> None:
    """The disclosure decision for a player character, taken by the statement right before the response leaves
    (P15-C13-S02-T03 correction F-3, C-3): the player-character visibility rule is judged inside that one statement,
    with the caller's authority from the embedded authority statement (`dnd_ai.queries.pc_visibility`). A delegation
    revoked, or a submitted draft returned to its origin, before this statement is the same 404 as `_require_published_
    character` gives; a change committed after it does not retract the response. Any other character passes (its rule
    is the early check's)."""
    visible = gated_entity_names(
        connection,
        [character_id],
        gate=build_pc_gate(
            user_id=access.user_id,
            campaign_id=access.campaign_id,
            world_id=timeline_world_id(connection, access.timeline_id),
            capability="canon.edit",
            mode="reference",
        ),
    )
    if character_id not in visible:
        raise NotFoundError()


def _require_published_character(
    connection: Connection, access: AccessContext, character_id: uuid.UUID
) -> None:
    """A draft, proposed, approved, or rejected NPC definition is the same 404
    as a nonexistent character for anyone without `canon.edit` (Phase 15.1);
    archived and superseded ones stay readable so history stays referenceable.
    Player characters are not lifecycle-managed and are unaffected."""
    hidden = lifecycle_hidden_entity_ids(
        connection,
        world_id=timeline_world_id(connection, access.timeline_id),
        mode="reference",
        viewer_user_id=access.user_id,
        campaign_id=access.campaign_id,
        can_edit_canon=access.has_capability("canon.edit"),
    )
    if character_id in hidden:
        raise NotFoundError()


def character_sections(
    access: AccessContext,
    *,
    character_id: uuid.UUID,
    tier: CharacterDetailTier,
    has_section: bool,
) -> CharacterSectionsResponse:
    """The section eligibility of a character the caller has already been allowed to read (the
    entity-level `campaign.view` deny and the published-character check have passed, and `tier` is
    `resolve_character_detail_tier`'s answer; plan section 12.4). Each flag repeats the test its own
    endpoint applies after those shared checks: the sheet needs the full tier, the relationships
    need the summary or full tier (the public tier is refused them), and the parties need
    `character.view_knowledge` for this character, at any tier. The inventory opens for either
    inventory tier (`resolve_character_inventory_access`, the endpoint's own decision), so a reader
    holding only `character.view_inventory` is offered the inventory and nothing else full; publication
    adds nothing to it or to the parties. `public_profile` is true at the public tier, and at the
    other tiers when the response carries a section (`has_section`). The agreement tests hold these
    to the endpoints."""
    return CharacterSectionsResponse(
        details=True,
        sheet=tier == "full",
        relationships=tier != "public_profile",
        inventory=resolve_character_inventory_access(access, character_id=character_id) != "none",
        parties=access.has_capability("character.view_knowledge", character_id=character_id),
        public_profile=tier == "public_profile" or has_section,
    )


def _public_profile_response(profile: ReleasedProfile) -> CharacterPublicProfileResponse:
    def value(released: ReleasedValue | None) -> CharacterIdentityValueResponse | None:
        return (
            None
            if released is None
            else CharacterIdentityValueResponse(code=released.code, label=released.label)
        )

    return CharacterPublicProfileResponse(
        summary=profile.summary,
        appearance=profile.appearance,
        background=profile.background,
        species=value(profile.species),
        size=value(profile.size),
    )


@router.get(
    "/campaigns/{campaign_id}/characters/{character_id}",
    response_model=CharacterResponse | PublicCharacterResponse,
    status_code=200,
)
def get_character_endpoint(
    character_id: uuid.UUID,
    # campaign_id is not otherwise used in this body — require_campaign_
    # capability's own returned dependency callable declares campaign_id
    # itself and binds it from the URL path independently, the same way
    # every other capability-gated route's path parameter resolves.
    #
    # allow_foundry_access=True, foundry_scope=encounter_read (Phase 11R
    # workstream F, scope-enforced by the Workstream 11R High-severity
    # correction): this route is what closes the "current location or
    # encounter" exit criterion for a paired Foundry device
    # (active_encounter_id below). get_character_inventory_endpoint below
    # deliberately does not opt in — it is not part of the bounded
    # adapter-facing surface any Phase 11 workstream built. The legacy
    # FoundrySystem credential is retired (dnd_ai.api.auth) and can never
    # reach this route at all.
    access: Annotated[
        AccessContext,
        Depends(
            require_campaign_capability(
                _CHARACTER_VIEW_CAPABILITY,
                allow_foundry_access=True,
                foundry_scope=_ENCOUNTER_READ_SCOPE,
            )
        ),
    ],
    connection: Annotated[Connection, Depends(get_connection)],
) -> CharacterResponse | PublicCharacterResponse:
    if not access.has_capability(_CHARACTER_VIEW_CAPABILITY, entity_id=character_id):
        # An entity-targeted `campaign.view` resource-grant deny —
        # indistinguishable from a nonexistent character, keeping this
        # reused detail route in agreement with the Phase 13D World
        # Explorer search (`dnd_ai.api.world_explorer`), which excludes a
        # `campaign.view`-denied `entity_id` in SQL. A character's own
        # `core.entities.entity_id` is its `character_id` (class-table
        # inheritance), so it is a valid `security.resource_grants.
        # entity_id` target. This deny is a coarser gate than the
        # character-view tier below: it removes the resource entirely
        # rather than downgrading detail. The quest/organization/dungeon
        # detail routes were hardened the same way
        # (docs/api/READ_API.md §4.2, §10.8).
        raise NotFoundError()
    _require_published_character(connection, access, character_id)

    # A paired Foundry credential is not served the public tier: the adapter's contract is
    # `CharacterResponse`, and the sheet and inventory routes set the portal-only precedent (A4).
    tier = resolve_character_detail_tier(
        access, character_id=character_id, allow_public_tier=not is_foundry_access(access)
    )
    if tier == "public_profile":
        public = read_public_character(connection, access=access, character_id=character_id)
        if public is None:
            raise NotFoundError()
        _confirm_visible_character(connection, access, character_id)
        return PublicCharacterResponse(
            view_tier="public_profile",
            character_id=character_id,
            name=public.name,
            character_kind=public.character_kind,  # type: ignore[arg-type]
            sections=character_sections(
                access, character_id=character_id, tier=tier, has_section=True
            ),
            public_profile=_public_profile_response(public.profile),
        )
    include_full = tier == "full"

    # The summary and full tiers carry the released profile for a reader who may read it (D11) and
    # when this campaign has a release; a `view_public_profile` deny nulls the section only.
    released = (
        read_released_profile(connection, campaign_id=access.campaign_id, character_id=character_id)
        if may_read_released_profile(access, character_id, holds_view_tier=True)
        else None
    )

    world_id = timeline_world_id(connection, access.timeline_id)
    # The encounter detail route's own split (api.encounters.get_encounter_endpoint):
    # `canon.edit` reads unfiltered, every other member through a discovery audience.
    encounter_reader: EncounterReader = (
        UNFILTERED_ENCOUNTER_READER
        if access.has_capability("canon.edit")
        else EncounterAudience(
            visibility=resolve_world_entity_visibility(access, connection),
            world_id=world_id,
            timeline_id=access.timeline_id,
        )
    )
    view = get_character_view(
        connection,
        character_id=character_id,
        timeline_id=access.timeline_id,
        expected_world_id=world_id,
        include_full=include_full,
        campaign_id=access.campaign_id,
        encounter_reader=encounter_reader,
    )

    status = get_entity_status_summary(
        connection, entity_id=character_id, hidden_entity_ids=frozenset()
    )
    _confirm_visible_character(connection, access, character_id)
    return CharacterResponse(
        view_tier=tier,
        public_profile=None if released is None else _public_profile_response(released),
        authoring=record_authoring_response(
            connection,
            access=access,
            entity_type_code=view.character_kind,
            entity_id=character_id,
        ),
        sections=character_sections(
            access, character_id=character_id, tier=tier, has_section=released is not None
        ),
        character_id=view.character_id,
        name=view.name,
        character_kind=view.character_kind,  # type: ignore[arg-type]
        canon_status=status.canon_status,
        lifecycle_status=status.lifecycle_status,
        species_code=view.species_code,
        size_category=view.size_category,
        current_hit_points=view.current_hit_points,
        maximum_hit_points=view.maximum_hit_points,
        temporary_hit_points=view.temporary_hit_points,
        exhaustion_level=view.exhaustion_level,
        death_save_successes=view.death_save_successes,
        death_save_failures=view.death_save_failures,
        current_location_id=view.current_location_id,
        active_encounter_id=view.active_encounter_id,
        conditions=(
            None
            if view.conditions is None
            else [
                CharacterConditionResponse(
                    condition_id=c.condition_id,
                    condition_code=c.condition_code,
                    source_description=c.source_description,
                )
                for c in view.conditions
            ]
        ),
        resources=(
            None
            if view.resources is None
            else [
                CharacterResourceResponse(
                    resource_definition_id=r.resource_definition_id,
                    resource_code=r.resource_code,
                    current_amount=r.current_amount,
                    maximum_amount=r.maximum_amount,
                )
                for r in view.resources
            ]
        ),
        # A paired Foundry credential has no controller route (plan R6), so it is offered none.
        controller_operations=(
            [] if is_foundry_access(access) else controller_operations_for(access, character_id)
        ),
    )


class CharacterPartyResponse(BaseModel):
    party_id: uuid.UUID
    name: str


class CharacterPartiesResponse(BaseModel):
    character_id: uuid.UUID
    # Whether the caller may open a party's own page (the member page needs `canon.edit`); decided
    # here, once, so the portal never guesses it.
    can_open: bool
    items: list[CharacterPartyResponse]
    # The effective campaign clock reading the list was judged at (B1-DEF7a), or null when the
    # campaign has none; `clock_unset` then means current membership is undetermined and `items`
    # is empty whether or not memberships exist. Additive.
    as_of: str | None = None
    clock_unset: bool = False


@router.get(
    "/campaigns/{campaign_id}/characters/{character_id}/parties",
    response_model=CharacterPartiesResponse,
    status_code=200,
)
def list_character_parties_endpoint(
    character_id: uuid.UUID,
    access: Annotated[
        AccessContext, Depends(require_campaign_capability(_CHARACTER_VIEW_CAPABILITY))
    ],
    connection: Annotated[Connection, Depends(get_connection)],
) -> CharacterPartiesResponse:
    """The parties the selected character currently belongs to — an informational affiliation
    list for the campaign Info Box, never a knowledge perspective.

    It is offered only for a character the caller may take the perspective of
    (`character.view_knowledge`, the capability the session bootstrap lists characters under) that
    is a visible character of this campaign's own world; anything else is the identical fixed 404
    a nonexistent character gets, so neither a restricted character nor a party is disclosed. The
    list is the complete current membership (`list_character_parties`), never paged; archived
    parties appear only for an editor, as in every party read."""
    if not access.has_capability(_CHARACTER_VIEW_CAPABILITY, entity_id=character_id):
        raise NotFoundError()
    if not access.has_capability("character.view_knowledge", character_id=character_id):
        raise NotFoundError()
    _require_published_character(connection, access, character_id)
    in_world = connection.execute(
        text("SELECT 1 FROM core.entities WHERE entity_id = :e AND world_id = :w"),
        {"e": character_id, "w": timeline_world_id(connection, access.timeline_id)},
    ).scalar()
    if in_world is None:
        raise NotFoundError()
    editor = access.has_capability(_CHARACTER_MANAGE_CAPABILITY)
    # Authorization above runs before the clock is consulted, so an unauthorized caller learns
    # nothing about the clock or memberships.
    clock = resolve_membership_clock(connection, timeline_id=access.timeline_id)
    parties = list_character_parties(
        connection,
        campaign_id=access.campaign_id,
        timeline_id=access.timeline_id,
        character_id=character_id,
        include_archived=editor,
        membership_clock=clock,
    )
    _confirm_visible_character(connection, access, character_id)
    return CharacterPartiesResponse(
        character_id=character_id,
        can_open=editor,
        items=[CharacterPartyResponse(party_id=p.party_id, name=p.name) for p in parties],
        as_of=clock.display,
        clock_unset=not clock.is_set,
    )


class RelationshipParticipantResponse(BaseModel):
    entity_id: uuid.UUID
    name: str
    entity_type_code: str
    # The World category the participant browses under; the portal builds a link from it only when
    # `can_open` is true.
    category: str | None
    role: str
    role_label: str
    is_self: bool
    can_open: bool


class RelationshipDetailsResponse(BaseModel):
    """Only the campaign-visible and structural typed fields; every one optional."""

    family_unit_name: str | None = None
    job_title: str | None = None
    ownership_share: int | None = None
    office: str | None = None
    rank: str | None = None
    in_force: bool | None = None
    distance_text: str | None = None
    travel_time_text: str | None = None
    travel_mode: str | None = None


class CharacterRelationshipResponse(BaseModel):
    relationship_id: uuid.UUID
    kind: str
    kind_label: str
    relationship_type: str
    relationship_type_label: str
    symmetric: bool
    participants: list[RelationshipParticipantResponse]
    started: str | None
    ended_at: str | None
    period_status: str
    current_status_label: str | None
    details: RelationshipDetailsResponse


class CharacterRelationshipsResponse(BaseModel):
    character_id: uuid.UUID
    as_of: str | None
    truncated: bool
    items: list[CharacterRelationshipResponse]


@router.get(
    "/campaigns/{campaign_id}/characters/{character_id}/relationships",
    response_model=CharacterRelationshipsResponse,
    status_code=200,
)
def list_character_relationships_endpoint(
    character_id: uuid.UUID,
    access: Annotated[
        AccessContext, Depends(require_campaign_capability(_CHARACTER_VIEW_CAPABILITY))
    ],
    connection: Annotated[Connection, Depends(get_connection)],
) -> CharacterRelationshipsResponse:
    """The reader view of a character's relationships — see this module's docstring. Available
    exactly when the character page itself is; anything else is the same fixed 404 a nonexistent
    character gets."""
    if not access.has_capability(_CHARACTER_VIEW_CAPABILITY, entity_id=character_id):
        raise NotFoundError()
    _require_published_character(connection, access, character_id)
    # Either tier opens the page; only the fixed 404 for neither is needed here.
    resolve_character_view_tier(access, character_id=character_id)
    world_id = timeline_world_id(connection, access.timeline_id)
    in_world = connection.execute(
        text("SELECT 1 FROM core.entities WHERE entity_id = :e AND world_id = :w"),
        {"e": character_id, "w": world_id},
    ).scalar()
    if in_world is None:
        raise NotFoundError()

    result = list_character_relationships_for_reader(
        connection,
        world_id=world_id,
        timeline_id=access.timeline_id,
        character_id=character_id,
        visibility=resolve_world_entity_visibility(access, connection, reader_only=True),
    )
    _confirm_visible_character(connection, access, character_id)
    return CharacterRelationshipsResponse(
        character_id=character_id,
        as_of=result.as_of,
        truncated=result.truncated,
        items=[
            CharacterRelationshipResponse(
                relationship_id=item.relationship_id,
                kind=item.kind,
                kind_label=item.kind_label,
                relationship_type=item.relationship_type,
                relationship_type_label=item.relationship_type_label,
                symmetric=item.symmetric,
                participants=[
                    RelationshipParticipantResponse(
                        entity_id=p.entity_id,
                        name=p.name,
                        entity_type_code=p.entity_type_code,
                        category=p.category,
                        role=p.role,
                        role_label=p.role_label,
                        is_self=p.is_self,
                        can_open=not p.is_self
                        and can_open_participant(access, p.category, p.entity_id),
                    )
                    for p in item.participants
                ],
                started=item.started,
                ended_at=item.ended_at,
                period_status=item.period_status,
                current_status_label=item.current_status_label,
                details=RelationshipDetailsResponse(**item.details),
            )
            for item in result.items
        ],
    )


@router.get(
    "/campaigns/{campaign_id}/characters/{character_id}/inventory",
    response_model=list[InventoryItemResponse] | list[RestrictedInventoryItemResponse],
    status_code=200,
)
def get_character_inventory_endpoint(
    character_id: uuid.UUID,
    access: Annotated[
        AccessContext, Depends(require_campaign_capability(_CHARACTER_VIEW_CAPABILITY))
    ],
    connection: Annotated[Connection, Depends(get_connection)],
) -> list[InventoryItemResponse] | list[RestrictedInventoryItemResponse]:
    inventory_access = resolve_character_inventory_access(access, character_id=character_id)
    if inventory_access == "none" and not access.has_capability(
        _CHARACTER_VIEW_CAPABILITY, entity_id=character_id
    ):
        # The same entity-targeted `campaign.view` deny the character
        # detail route honors — a subresource of a character the caller may
        # not see must itself be indistinguishable from nonexistent.
        raise NotFoundError()
    _require_published_character(connection, access, character_id)

    if inventory_access == "none":
        # Neither inventory tier: the summary tier alone is not enough to see inventory contents
        # (see this module's docstring), and an explicit `character.view_inventory` deny lands
        # here too. Raised identically to "neither capability held".
        raise CharacterViewNotAuthorizedError(
            f"user {access.user_id} holds no inventory access for character {character_id}"
        )

    items = get_inventory_view(
        connection,
        holder_entity_id=character_id,
        campaign_id=access.campaign_id,
        expected_world_id=timeline_world_id(connection, access.timeline_id),
        # Only the full tier reveals GM properties and unpublished instances; `inventory_only`
        # never does, whatever else the caller holds.
        reveal_all_properties=(
            inventory_access == "full"
            and access.has_capability(_CHARACTER_MANAGE_CAPABILITY, character_id=character_id)
        ),
    )

    if inventory_access == "inventory_only":
        _confirm_visible_character(connection, access, character_id)
        return [
            RestrictedInventoryItemResponse(
                item_instance_id=item.item_instance_id,
                name=item.name,
                display_name=item.display_name,
                item_category_code=item.item_category_code,
                rarity=item.rarity,
                quantity=item.quantity,
                is_equipped=item.is_equipped,
                is_destroyed=item.is_destroyed,
                is_attuned=item.is_attuned,
                ownership=item.ownership,  # type: ignore[arg-type]
                identification_level=item.identification_level,
                properties=item.properties,
            )
            for item in restrict_inventory_view(items, holder_entity_id=character_id)
        ]

    _confirm_visible_character(connection, access, character_id)
    return [
        InventoryItemResponse(
            item_instance_id=item.item_instance_id,
            display_name=item.display_name,
            item_category_code=item.item_category_code,
            rarity=item.rarity,
            quantity=item.quantity,
            condition_percentage=item.condition_percentage,
            charges_current=item.charges_current,
            charges_maximum=item.charges_maximum,
            is_equipped=item.is_equipped,
            is_destroyed=item.is_destroyed,
            is_attuned=item.is_attuned,
            owner_entity_id=item.owner_entity_id,
            identification_level=item.identification_level,
            properties=item.properties,
            name=item.name,
            last_event_id=item.last_event_id,
            ownership_last_event_id=item.ownership_last_event_id,
            requires_attunement=item.requires_attunement,
        )
        for item in items
    ]


@router.get(
    "/campaigns/{campaign_id}/characters/{character_id}/sheet",
    response_model=CharacterSheetResponse,
    status_code=200,
)
def get_character_sheet_endpoint(
    character_id: uuid.UUID,
    access: Annotated[
        AccessContext, Depends(require_campaign_capability(_CHARACTER_VIEW_CAPABILITY))
    ],
    connection: Annotated[Connection, Depends(get_connection)],
) -> CharacterSheetResponse:
    if not access.has_capability(_CHARACTER_VIEW_CAPABILITY, entity_id=character_id):
        # The same entity-targeted `campaign.view` deny the character
        # detail and inventory routes honor — a subresource of a character
        # the caller may not see must itself be indistinguishable from
        # nonexistent, even when the caller separately holds canon.edit or
        # character.view_full.
        raise NotFoundError()
    _require_published_character(connection, access, character_id)

    if not resolve_character_view_tier(access, character_id=character_id):
        # The summary tier alone is not enough to see the mechanical sheet
        # — see this module's docstring. Raised identically to "neither
        # capability held," which resolve_character_view_tier itself
        # already raises for that case.
        raise CharacterViewNotAuthorizedError(
            f"user {access.user_id} holds only the summary tier for character {character_id}, "
            "insufficient for the sheet"
        )

    view = get_character_sheet_view(
        connection,
        character_id=character_id,
        expected_world_id=timeline_world_id(connection, access.timeline_id),
        campaign_id=access.campaign_id,
    )

    _confirm_visible_character(connection, access, character_id)
    return CharacterSheetResponse(
        character_id=view.character_id,
        name=view.name,
        character_kind=view.character_kind,  # type: ignore[arg-type]
        species_code=view.species_code,
        species_display_name=view.species_display_name,
        size_category=view.size_category,
        character_build_id=view.character_build_id,
        build_label=view.build_label,
        ruleset_code=view.ruleset_code,
        ruleset_display_name=view.ruleset_display_name,
        ruleset_version_id=view.ruleset_version_id,
        ruleset_version_label=view.ruleset_version_label,
        total_level=view.total_level,
        proficiency_bonus=view.proficiency_bonus,
        class_levels=[
            CharacterSheetClassLevelResponse(
                class_id=c.class_id,
                class_code=c.class_code,
                class_display_name=c.class_display_name,
                level=c.level,
                hit_die=c.hit_die,
                subclass_id=c.subclass_id,
                subclass_code=c.subclass_code,
                subclass_display_name=c.subclass_display_name,
            )
            for c in view.class_levels
        ],
        ability_scores=[
            CharacterSheetAbilityScoreResponse(
                ability_id=a.ability_id,
                ability_code=a.ability_code,
                ability_display_name=a.ability_display_name,
                score=a.score,
                modifier=a.modifier,
            )
            for a in view.ability_scores
        ],
        skills=[
            CharacterSheetSkillResponse(
                skill_id=s.skill_id,
                code=s.code,
                display_name=s.display_name,
                governing_ability_code=s.governing_ability_code,
                governing_ability_modifier=s.governing_ability_modifier,
                is_proficient=s.is_proficient,
                is_expertise=s.is_expertise,
                bonus=s.bonus,
                passive_score=s.passive_score,
            )
            for s in view.skills
        ],
        saving_throws=[
            CharacterSheetSavingThrowResponse(
                ability_id=st.ability_id,
                ability_code=st.ability_code,
                ability_display_name=st.ability_display_name,
                ability_modifier=st.ability_modifier,
                is_proficient=st.is_proficient,
                bonus=st.bonus,
            )
            for st in view.saving_throws
        ],
        other_proficiencies=[
            CharacterSheetProficiencyResponse(
                proficiency_type_code=p.proficiency_type_code,
                proficiency_type_display_name=p.proficiency_type_display_name,
                target_label=p.target_label,
                is_expertise=p.is_expertise,
            )
            for p in view.other_proficiencies
        ],
        features=[
            CharacterSheetFeatureResponse(
                feature_id=f.feature_id,
                code=f.code,
                display_name=f.display_name,
                description=f.description,
                granted_at_level=f.granted_at_level,
                source_category=f.source_category,
            )
            for f in view.features
        ],
        spellcasting_profiles=[
            CharacterSheetSpellcastingProfileResponse(
                character_spellcasting_profile_id=p.character_spellcasting_profile_id,
                class_id=p.class_id,
                class_code=p.class_code,
                class_display_name=p.class_display_name,
                spellcasting_ability_id=p.spellcasting_ability_id,
                spellcasting_ability_code=p.spellcasting_ability_code,
                spellcasting_ability_display_name=p.spellcasting_ability_display_name,
                spellcasting_ability_modifier=p.spellcasting_ability_modifier,
                spell_attack_bonus=p.spell_attack_bonus,
                spell_save_dc=p.spell_save_dc,
                spells=[
                    CharacterSheetSpellResponse(
                        spell_id=sp.spell_id,
                        code=sp.code,
                        display_name=sp.display_name,
                        level=sp.level,
                        school=sp.school,
                        casting_time=sp.casting_time,
                        range=sp.range,
                        duration=sp.duration,
                        description=sp.description,
                        damage_type_code=sp.damage_type_code,
                        damage_type_display_name=sp.damage_type_display_name,
                        is_known=sp.is_known,
                        is_prepared=sp.is_prepared,
                    )
                    for sp in p.spells
                ],
            )
            for p in view.spellcasting_profiles
        ],
        languages=[
            CharacterSheetLanguageResponse(
                language_id=lang.language_id, code=lang.code, display_name=lang.display_name
            )
            for lang in view.languages
        ],
        senses=[
            CharacterSheetSenseResponse(sense_type=s.sense_type, range_feet=s.range_feet)
            for s in view.senses
        ],
        movements=[
            CharacterSheetMovementResponse(movement_type=m.movement_type, speed_feet=m.speed_feet)
            for m in view.movements
        ],
    )
