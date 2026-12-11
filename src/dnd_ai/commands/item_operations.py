"""Item runtime operations (Phase 15 checkpoint 15.3B-1b).

Award, transfer, equip, unequip, consume, damage, repair, destroy, attune and end attunement.
Each records one causal event, writes the state it changes, and records one `narrative.event_effects`
row per changed component with the previous and new values (which is what an event correction
needs to undo it), all in the caller's transaction. Possession, mechanical state and attunement are
the route campaign's rows (`campaign.campaign_inventory_entries`, `campaign_item_state`,
`campaign_item_attunements`; plan P15-C19 section 3.1); the shared owner (`campaign.item_ownership`) is
timeline narrative state, the same for every campaign.

Rules shared by every operation:

- The item and every character, container item or place it names must be a published (`canon`,
  `active`) definition of the campaign's world; a draft or archived one is refused.
- `campaign.campaign_item_state.last_event_id` of the route campaign is the item's mechanical-state
  token. Every operation except an ownership change writes it, so `expected_last_event_id` (the event
  the caller last saw, `None` when the campaign has no state for the item yet) goes stale whichever of
  the campaign's mechanical tables another of its operations changed, and never because of another
  campaign. A mismatch is a stale write with `detail.side` `campaign_item`.
- `campaign.item_ownership.last_event_id` is the separate ownership token (ADR 0021 section 3.1.1,
  R19-11). Award and transfer take a required `ownership` intent (`unchanged` or `assign_to_holder`,
  no default); only `assign_to_holder` and `change_item_ownership` read, lock and check it, and a
  mismatch is a stale write with `detail.side` `ownership`. Mechanical use never changes ownership.
- A destroyed item takes no further operation. An equipped or attuned item does not change
  holder, and is not destroyed or fully consumed, until it is unequipped or its attunement ended.
- Time is the explicit world time or the campaign clock.

Lock order: operation scope (world, membership rows, account, campaign `FOR SHARE`); a per-campaign
advisory lock when the destination is a container (it serializes the campaign's placements, so two
concurrent placements cannot form a loop) and a per-(campaign, character) advisory lock for attunement
(the three-item limit); every named entity `FOR SHARE` in id order; the item instance `FOR UPDATE`;
then the ownership row `FOR UPDATE` (only for an operation that checks or writes ownership); then the
route campaign's inventory entry, item state and attunement rows `FOR UPDATE`. Attuning also refuses
an item whose definition belongs to another ruleset version than the campaign's pin (ED-12), before
any advisory or row lock. A controller's attunement (P15-C20-S03, C20-R13) re-reads the character's
identification of the item after the item instance `FOR UPDATE` (F-S03-1): the only identification
writer (`commands.items._identify_item_impl`) takes that same row lock before its identification row,
so the re-read is serialized against every downgrade without a lock of its own.
"""

import json
import uuid
from dataclasses import dataclass, field
from typing import Any, Final

from sqlalchemy import Connection, text

from dnd_ai.domain.authoring import normalize_description
from dnd_ai.domain.authorization import AuthorizationPlan
from dnd_ai.domain.content_authoring import diff_fields
from dnd_ai.domain.item_runtime import (
    HOLDER_TYPE_CODES,
    MAX_ATTUNEMENTS_PER_CHARACTER,
    OPERATION_EVENTS,
    OWNER_TYPE_CODES,
    OWNERSHIP_INTENTS,
    AttunementNotAllowedError,
    ItemAlreadyPlacedError,
    ItemAttunedError,
    ItemContainerInvalidError,
    ItemDefinitionVersionMismatchError,
    ItemDestroyedError,
    ItemEquippedError,
    ItemHolderInvalidError,
    ItemNotHeldError,
    ItemOperationInvalidError,
    OwnershipHolderRequiredError,
    OwnershipIntent,
    OwnershipIntentRequiredError,
    OwnershipTokenRequiredError,
    StaleCampaignItemError,
    StaleOwnershipError,
    normalize_percentage_amount,
    normalize_quantity,
)

from ._content import EntityNotFoundError
from ._effect_attribution import record_effect_attributions
from ._operations import OperationScope, lock_operation_scope
from ._shared import require_state_targetable, validate_session_campaign
from .events import EventParticipant, _insert_event_row
from .quest_runtime import time_or_clock


class _Unset:
    """Marks an ownership token that was not supplied (or is not checked by this operation)."""


UNSET: Final = _Unset()
Token = uuid.UUID | None | _Unset

_CONTAINER_DEPTH_LIMIT = 50


@dataclass(frozen=True)
class ItemOperationResult:
    item_instance_id: uuid.UUID
    world_id: uuid.UUID
    event_id: uuid.UUID
    operation: str
    inventory_entry_id: uuid.UUID | None = None
    changed_fields: dict[str, object] = field(default_factory=dict)
    #: The `item_ownership` row an operation wrote, with its own bounded audit diff (R9: one audit row
    #: per state family). `None` when the operation did not change ownership.
    ownership_record_id: uuid.UUID | None = None
    ownership_changed_fields: dict[str, object] = field(default_factory=dict)


@dataclass
class _State:
    item_state_id: uuid.UUID | None
    quantity: int = 1
    condition_percentage: int | None = None
    charges_current: int | None = None
    charges_maximum: int | None = None
    is_equipped: bool = False
    is_destroyed: bool = False
    last_event_id: uuid.UUID | None = None

    def snapshot(self) -> dict[str, Any]:
        return {
            "quantity": self.quantity,
            "condition_percentage": self.condition_percentage,
            "is_equipped": self.is_equipped,
            "is_destroyed": self.is_destroyed,
        }


@dataclass
class _Entry:
    inventory_entry_id: uuid.UUID | None
    holder_entity_id: uuid.UUID | None = None
    container_id: uuid.UUID | None = None
    location_id: uuid.UUID | None = None

    def place(self) -> dict[str, str | None]:
        return {
            "holder_entity_id": _text(self.holder_entity_id),
            "container_id": _text(self.container_id),
            "location_id": _text(self.location_id),
        }

    @property
    def is_placed(self) -> bool:
        return any((self.holder_entity_id, self.container_id, self.location_id))


@dataclass
class _Context:
    connection: Connection
    world_id: uuid.UUID
    timeline_id: uuid.UUID
    campaign_id: uuid.UUID
    item_id: uuid.UUID
    state: _State
    entry: _Entry
    owner_row: uuid.UUID | None  # item_ownership_id, when there is a row
    owner: uuid.UUID | None
    owner_acquired: uuid.UUID | None  # item_ownership.acquired_world_time_id; null is a value
    owner_token: uuid.UUID | None  # item_ownership.last_event_id (the ownership token)
    attunement_id: uuid.UUID | None
    attuned_character_id: uuid.UUID | None
    requires_attunement: bool
    #: The acting user, recorded on the origin attributions of this operation's effects.
    actor_user_id: uuid.UUID | None = None


def _text(value: uuid.UUID | None) -> str | None:
    return None if value is None else str(value)


# --- locking and reading -------------------------------------------------------------------------


def _require_item_in_world(connection: Connection, world_id: uuid.UUID, item_id: uuid.UUID) -> None:
    row = connection.execute(
        text("""
            SELECT e.world_id, et.code FROM core.entities e
            JOIN core.entity_types et ON et.entity_type_id = e.entity_type_id
            WHERE e.entity_id = :i
        """),
        {"i": item_id},
    ).one_or_none()
    if row is None or row.world_id != world_id or row.code != "item_instance":
        raise EntityNotFoundError(f"item {item_id} is not in this world")


_FULLY_IDENTIFIED = "fully_identified"


def require_full_identification(
    connection: Connection,
    *,
    timeline_id: uuid.UUID,
    knower_id: uuid.UUID,
    item_instance_id: uuid.UUID,
) -> None:
    """C20-R13: the knower's identification of the item on the timeline is `fully_identified`, otherwise
    `attunement_not_allowed`, the same refusal as an item that needs no attunement (so it does not reveal whether this
    one does). A plain read: it is authoritative only while the caller holds the item instance `FOR UPDATE`, which every
    identification write takes first (`_attune_item_impl`); read before that, it is an early refusal and nothing more."""
    level = connection.execute(
        text("""
            SELECT identification_level FROM knowledge.item_identification
            WHERE timeline_id = :timeline AND item_instance_id = :item AND knower_entity_id = :character
        """),
        {"timeline": timeline_id, "item": item_instance_id, "character": knower_id},
    ).scalar()
    if level != _FULLY_IDENTIFIED:
        raise AttunementNotAllowedError(f"item {item_instance_id} cannot be attuned")


def _require_world_entity(
    connection: Connection, world_id: uuid.UUID, entity_id: uuid.UUID, type_codes: frozenset[str]
) -> None:
    row = connection.execute(
        text("""
            SELECT e.world_id, et.code FROM core.entities e
            JOIN core.entity_types et ON et.entity_type_id = e.entity_type_id
            WHERE e.entity_id = :i
        """),
        {"i": entity_id},
    ).one_or_none()
    if row is None or row.world_id != world_id or row.code not in type_codes:
        raise ItemHolderInvalidError(f"entity {entity_id} is not usable here")


def _is_location(connection: Connection, world_id: uuid.UUID, location_id: uuid.UUID) -> bool:
    return (
        connection.execute(
            text("""
                SELECT 1 FROM world.locations l
                JOIN core.entities e ON e.entity_id = l.location_id
                WHERE l.location_id = :l AND e.world_id = :w
            """),
            {"l": location_id, "w": world_id},
        ).scalar()
        is not None
    )


def _load(
    connection: Connection,
    *,
    world_id: uuid.UUID,
    timeline_id: uuid.UUID,
    campaign_id: uuid.UUID,
    item_id: uuid.UUID,
    with_ownership: bool,
    with_mechanics: bool,
) -> _Context:
    # Plan section 3.6: the ownership row (item 5) is locked before the route campaign's mechanical rows
    # (item 6), and only by an operation that checks or writes ownership; an ownership change reads no
    # mechanical row. No mechanical row of another campaign, the legacy timeline tables or an ancestor is read.
    owner_row = None
    if with_ownership:
        owner_row = connection.execute(
            text("""
                SELECT item_ownership_id, owner_entity_id, acquired_world_time_id, last_event_id
                FROM campaign.item_ownership
                WHERE timeline_id = :t AND item_instance_id = :i FOR UPDATE
            """),
            {"t": timeline_id, "i": item_id},
        ).one_or_none()
    if not with_mechanics:
        return _Context(
            connection=connection,
            world_id=world_id,
            timeline_id=timeline_id,
            campaign_id=campaign_id,
            item_id=item_id,
            state=_State(item_state_id=None),
            entry=_Entry(inventory_entry_id=None),
            owner_row=None if owner_row is None else owner_row.item_ownership_id,
            owner=None if owner_row is None else owner_row.owner_entity_id,
            owner_acquired=None if owner_row is None else owner_row.acquired_world_time_id,
            owner_token=None if owner_row is None else owner_row.last_event_id,
            attunement_id=None,
            attuned_character_id=None,
            requires_attunement=False,
        )
    state_row = (
        connection.execute(
            text("""
                SELECT campaign_item_state_id AS item_state_id, quantity, condition_percentage,
                       charges_current, charges_maximum, is_equipped, is_destroyed, last_event_id
                FROM campaign.campaign_item_state
                WHERE campaign_id = :c AND item_instance_id = :i FOR UPDATE
            """),
            {"c": campaign_id, "i": item_id},
        )
        .mappings()
        .one_or_none()
    )
    state = _State(item_state_id=None) if state_row is None else _State(**dict(state_row))
    entry_row = connection.execute(
        text("""
            SELECT campaign_inventory_entry_id AS inventory_entry_id, holder_entity_id,
                   container_id, location_id
            FROM campaign.campaign_inventory_entries
            WHERE campaign_id = :c AND item_instance_id = :i FOR UPDATE
        """),
        {"c": campaign_id, "i": item_id},
    ).one_or_none()
    entry = (
        _Entry(inventory_entry_id=None)
        if entry_row is None
        else _Entry(
            entry_row.inventory_entry_id,
            entry_row.holder_entity_id,
            entry_row.container_id,
            entry_row.location_id,
        )
    )
    attunement = connection.execute(
        text("""
            SELECT campaign_item_attunement_id AS item_attunement_id, character_id
            FROM campaign.campaign_item_attunements
            WHERE campaign_id = :c AND item_instance_id = :i AND broken_world_time_id IS NULL
            FOR UPDATE
        """),
        {"c": campaign_id, "i": item_id},
    ).one_or_none()
    requires = connection.execute(
        text("""
            SELECT d.requires_attunement FROM world.item_instances ii
            JOIN rules.item_definitions d ON d.item_definition_id = ii.item_definition_id
            WHERE ii.item_instance_id = :i
        """),
        {"i": item_id},
    ).scalar()
    return _Context(
        connection=connection,
        world_id=world_id,
        timeline_id=timeline_id,
        campaign_id=campaign_id,
        item_id=item_id,
        state=state,
        entry=entry,
        owner_row=None if owner_row is None else owner_row.item_ownership_id,
        owner=None if owner_row is None else owner_row.owner_entity_id,
        owner_acquired=None if owner_row is None else owner_row.acquired_world_time_id,
        owner_token=None if owner_row is None else owner_row.last_event_id,
        attunement_id=None if attunement is None else attunement.item_attunement_id,
        attuned_character_id=None if attunement is None else attunement.character_id,
        requires_attunement=bool(requires),
    )


def _begin(
    connection: Connection,
    *,
    world_id: uuid.UUID,
    timeline_id: uuid.UUID,
    campaign_id: uuid.UUID,
    item_id: uuid.UUID,
    others: tuple[uuid.UUID | None, ...] = (),
    expected: Token = UNSET,
    expected_ownership: Token = UNSET,
    with_ownership: bool = False,
    with_mechanics: bool = True,
    advisory: str | None = None,
    actor_user_id: uuid.UUID | None = None,
    required_holder_id: uuid.UUID | None = None,
) -> _Context:
    _require_item_in_world(connection, world_id, item_id)
    if advisory is not None:
        connection.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"), {"k": advisory}
        )
    require_state_targetable(connection, item_id, *others)
    connection.execute(
        text("SELECT 1 FROM world.item_instances WHERE item_instance_id = :i FOR UPDATE"),
        {"i": item_id},
    )
    ctx = _load(
        connection,
        world_id=world_id,
        timeline_id=timeline_id,
        campaign_id=campaign_id,
        item_id=item_id,
        with_ownership=with_ownership,
        with_mechanics=with_mechanics,
    )
    # A controller intent (P15-C20-S03) names the character that must hold the item directly in the route campaign.
    # Checked under the item locks and before either token, so an item held elsewhere (or nowhere) is the 404 of a
    # nonexistent item and never discloses its token, its destroyed flag or any other state. Canonical callers pass none.
    if required_holder_id is not None and ctx.entry.holder_entity_id != required_holder_id:
        raise EntityNotFoundError(f"item {item_id} is not in this world")
    # Both tokens are compared under the locks. A stale one refuses the whole operation, naming the side
    # that was stale and nothing else (no other campaign's value is read into the message).
    if not isinstance(expected, _Unset) and expected != ctx.state.last_event_id:
        raise StaleCampaignItemError(f"item {item_id} changed since it was read")
    if (
        with_ownership
        and not isinstance(expected_ownership, _Unset)
        and expected_ownership != ctx.owner_token
    ):
        raise StaleOwnershipError(f"ownership of item {item_id} changed since it was read")
    ctx.actor_user_id = actor_user_id
    return ctx


# --- recording -------------------------------------------------------------------------------------


def _effect(
    ctx: _Context,
    *,
    event_id: uuid.UUID,
    time_id: uuid.UUID,
    component: str,
    previous: object,
    new: object,
) -> None:
    ctx.connection.execute(
        text("""
            INSERT INTO narrative.event_effects
                (event_id, target_entity_id, target_component, previous_value, new_value,
                 effective_world_time_id)
            VALUES (:e, :i, :c, CAST(:p AS jsonb), CAST(:n AS jsonb), :t)
        """),
        {
            "e": event_id,
            "i": ctx.item_id,
            "c": component,
            "p": None if previous is None else json.dumps(previous),
            "n": None if new is None else json.dumps(new),
            "t": time_id,
        },
    )
    # Every effect of an operation goes through here: attribute it at once, to the route campaign (ctx.campaign_id,
    # the campaign the caller authorized), so no operation can commit a protected effect without its origin.
    record_effect_attributions(
        ctx.connection,
        event_id=event_id,
        campaign_id=ctx.campaign_id,
        actor_user_id=ctx.actor_user_id,
    )


def _record(
    ctx: _Context,
    operation: str,
    *,
    time_id: uuid.UUID,
    session_id: uuid.UUID | None,
    note: str | None,
    participants: tuple[EventParticipant, ...] = (),
    event_type: str | None = None,
    cause_interaction_id: uuid.UUID | None = None,
    cause_event_id: uuid.UUID | None = None,
) -> uuid.UUID:
    default_type, name = OPERATION_EVENTS[operation]
    return _insert_event_row(
        ctx.connection,
        world_id=ctx.world_id,
        timeline_id=ctx.timeline_id,
        world_time_id=time_id,
        event_type_code=event_type or default_type,
        name=name,
        details=note,
        campaign_id=ctx.campaign_id,
        session_id=session_id,
        participants=participants,
        cause_interaction_id=cause_interaction_id,
        cause_event_id=cause_event_id,
    )


def _write_state(
    ctx: _Context, event_id: uuid.UUID, time_id: uuid.UUID, before: dict[str, Any]
) -> None:
    """Upsert the route campaign's `campaign_item_state` row with the event as its token.

    Every operation records an `item_state` effect, even when no field changed, because it
    carries the token before and after: an event correction restores the previous token, so the
    item's token always names its last event that is still in force."""
    s = ctx.state
    previous_token = s.last_event_id
    if s.item_state_id is None:
        s.item_state_id = ctx.connection.execute(
            text("""
                INSERT INTO campaign.campaign_item_state
                    (campaign_id, timeline_id, item_instance_id, quantity, condition_percentage,
                     charges_current, charges_maximum, is_equipped, is_destroyed, last_event_id)
                VALUES (:camp, :t, :i, :q, :c, :cc, :cm, :eq, :d, :e)
                RETURNING campaign_item_state_id
            """),
            {
                "camp": ctx.campaign_id,
                "t": ctx.timeline_id,
                "i": ctx.item_id,
                "q": s.quantity,
                "c": s.condition_percentage,
                "cc": s.charges_current,
                "cm": s.charges_maximum,
                "eq": s.is_equipped,
                "d": s.is_destroyed,
                "e": event_id,
            },
        ).scalar()
    else:
        ctx.connection.execute(
            text("""
                UPDATE campaign.campaign_item_state
                SET quantity = :q, condition_percentage = :c, is_equipped = :eq,
                    is_destroyed = :d, last_event_id = :e
                WHERE campaign_item_state_id = :s
            """),
            {
                "q": s.quantity,
                "c": s.condition_percentage,
                "eq": s.is_equipped,
                "d": s.is_destroyed,
                "e": event_id,
                "s": s.item_state_id,
            },
        )
    _effect(
        ctx,
        event_id=event_id,
        time_id=time_id,
        component="item_state",
        previous={**before, "last_event_id": _text(previous_token)},
        new={**s.snapshot(), "last_event_id": str(event_id)},
    )
    s.last_event_id = event_id


def _write_place(ctx: _Context, event_id: uuid.UUID, time_id: uuid.UUID, new: _Entry) -> uuid.UUID:
    previous = ctx.entry.place() if ctx.entry.inventory_entry_id is not None else None
    if ctx.entry.inventory_entry_id is None:
        entry_id = ctx.connection.execute(
            text("""
                INSERT INTO campaign.campaign_inventory_entries
                    (campaign_id, timeline_id, item_instance_id, holder_entity_id, container_id,
                     location_id, last_event_id)
                VALUES (:camp, :t, :i, :h, :c, :l, :e) RETURNING campaign_inventory_entry_id
            """),
            {
                "camp": ctx.campaign_id,
                "t": ctx.timeline_id,
                "i": ctx.item_id,
                "h": new.holder_entity_id,
                "c": new.container_id,
                "l": new.location_id,
                "e": event_id,
            },
        ).scalar()
        assert isinstance(entry_id, uuid.UUID)
    else:
        entry_id = ctx.entry.inventory_entry_id
        ctx.connection.execute(
            text("""
                UPDATE campaign.campaign_inventory_entries
                SET holder_entity_id = :h, container_id = :c, location_id = :l,
                    last_event_id = :e, updated_at = now()
                WHERE campaign_inventory_entry_id = :id
            """),
            {
                "h": new.holder_entity_id,
                "c": new.container_id,
                "l": new.location_id,
                "e": event_id,
                "id": entry_id,
            },
        )
    _effect(
        ctx,
        event_id=event_id,
        time_id=time_id,
        component="inventory_entries.location",
        previous=previous,
        new=new.place(),
    )
    ctx.entry = _Entry(entry_id, new.holder_entity_id, new.container_id, new.location_id)
    return entry_id


def _write_owner(
    ctx: _Context, event_id: uuid.UUID, time_id: uuid.UUID, owner: uuid.UUID | None
) -> uuid.UUID:
    """Upsert the shared ownership row with the event as its token; returns the row id."""
    if ctx.owner_row is None:
        row_id = ctx.connection.execute(
            text("""
                INSERT INTO campaign.item_ownership
                    (timeline_id, item_instance_id, owner_entity_id, acquired_world_time_id,
                     last_event_id)
                VALUES (:t, :i, :o, :w, :e)
                RETURNING item_ownership_id
            """),
            {"t": ctx.timeline_id, "i": ctx.item_id, "o": owner, "w": time_id, "e": event_id},
        ).scalar()
        assert isinstance(row_id, uuid.UUID)
    else:
        row_id = ctx.owner_row
        ctx.connection.execute(
            text("""
                UPDATE campaign.item_ownership
                SET owner_entity_id = :o, acquired_world_time_id = :w, last_event_id = :e
                WHERE item_ownership_id = :id
            """),
            {"o": owner, "w": time_id, "e": event_id, "id": row_id},
        )
    _effect(
        ctx,
        event_id=event_id,
        time_id=time_id,
        component="item_ownership",
        # The whole prior row state, so a correction restores the acquisition time too. The key is always present
        # on a row that existed (null is a value); an effect without it predates DEF-023's fix.
        previous=(
            {
                "owner_entity_id": _text(ctx.owner),
                "acquired_world_time_id": _text(ctx.owner_acquired),
            }
            if ctx.owner_row is not None
            else None
        ),
        new={"owner_entity_id": _text(owner)},
    )
    ctx.owner_row = row_id
    ctx.owner = owner
    ctx.owner_acquired = time_id
    ctx.owner_token = event_id
    return row_id


def _validate_intent(
    ownership: str,
    expected_ownership: Token,
    *,
    holder_entity_id: uuid.UUID | None,
    container_id: uuid.UUID | None = None,
    location_id: uuid.UUID | None = None,
) -> None:
    """The ownership intent is explicit, and an assigning one names a holder and its token (R19-11/12).

    Runs before any lock or write, so a refusal leaves nothing behind."""
    if ownership not in OWNERSHIP_INTENTS:
        raise OwnershipIntentRequiredError(f"unknown ownership intent {ownership!r}")
    if ownership == "assign_to_holder":
        if holder_entity_id is None or container_id is not None or location_id is not None:
            raise OwnershipHolderRequiredError("assign_to_holder needs a holder")
        require_ownership_token(ownership, expected_ownership)


def require_ownership_token(ownership: str, expected_ownership: Token) -> None:
    """An assigning intent must carry its ownership token; an explicit null is a supplied token (first placement).

    The routes call this before any idempotency lookup or reservation, so a replay never stands in for it."""
    if ownership == "assign_to_holder" and isinstance(expected_ownership, _Unset):
        raise OwnershipTokenRequiredError("assign_to_holder needs expected_ownership_event_id")


def _result(
    ctx: _Context,
    event_id: uuid.UUID,
    operation: str,
    before: dict[str, object],
    after: dict[str, object],
    entry_id: uuid.UUID | None = None,
    ownership_record_id: uuid.UUID | None = None,
    ownership_diff: dict[str, object] | None = None,
) -> ItemOperationResult:
    """`changed_fields` is the bounded audit diff: structural fields only keep their values."""
    return ItemOperationResult(
        item_instance_id=ctx.item_id,
        world_id=ctx.world_id,
        event_id=event_id,
        operation=operation,
        inventory_entry_id=entry_id or ctx.entry.inventory_entry_id,
        changed_fields=dict(diff_fields(before, after)),
        ownership_record_id=ownership_record_id,
        ownership_changed_fields=dict(ownership_diff or {}),
    )


def _require_live(ctx: _Context) -> None:
    if ctx.state.is_destroyed:
        raise ItemDestroyedError(f"item {ctx.item_id} is destroyed")


# --- the shared placement core (also used by the adapter command) ------------------------------


def _check_destination(
    connection: Connection,
    *,
    ctx: _Context,
    holder_id: uuid.UUID | None,
    container_id: uuid.UUID | None,
    location_id: uuid.UUID | None,
) -> None:
    if holder_id is not None:
        _require_world_entity(connection, ctx.world_id, holder_id, HOLDER_TYPE_CODES)
    if location_id is not None and not _is_location(connection, ctx.world_id, location_id):
        raise ItemHolderInvalidError(f"location {location_id} is not usable here")
    if container_id is not None:
        is_container = connection.execute(
            text("SELECT 1 FROM world.item_containers WHERE container_id = :c"),
            {"c": container_id},
        ).scalar()
        _require_world_entity(connection, ctx.world_id, container_id, frozenset({"item_instance"}))
        if is_container is None or container_id == ctx.item_id:
            raise ItemContainerInvalidError(f"{container_id} is not a container")
        # Walk up from the destination through the route campaign's possession rows only (another
        # campaign's containers never make a loop here): reaching this item would make a loop.
        cursor: uuid.UUID | None = container_id
        for _ in range(_CONTAINER_DEPTH_LIMIT):
            if cursor is None:
                break
            if cursor == ctx.item_id:
                raise ItemContainerInvalidError("that would place the item inside itself")
            cursor = connection.execute(
                text("""
                    SELECT container_id FROM campaign.campaign_inventory_entries
                    WHERE campaign_id = :camp AND item_instance_id = :c
                """),
                {"camp": ctx.campaign_id, "c": cursor},
            ).scalar()
        else:
            raise ItemContainerInvalidError("containers are nested too deeply")


def transfer_in_context(
    connection: Connection,
    *,
    world_id: uuid.UUID,
    timeline_id: uuid.UUID,
    campaign_id: uuid.UUID,
    item_id: uuid.UUID,
    time_id: uuid.UUID,
    holder_entity_id: uuid.UUID | None,
    container_id: uuid.UUID | None,
    location_id: uuid.UUID | None,
    ownership: OwnershipIntent,
    expected: uuid.UUID | None,
    expected_ownership: Token = UNSET,
    session_id: uuid.UUID | None = None,
    participants: tuple[EventParticipant, ...] = (),
    note: str | None = None,
    cause_interaction_id: uuid.UUID | None = None,
    cause_event_id: uuid.UUID | None = None,
    actor_user_id: uuid.UUID | None = None,
) -> ItemOperationResult:
    if sum(x is not None for x in (holder_entity_id, container_id, location_id)) > 1:
        raise ItemHolderInvalidError("name at most one of holder, container and location")
    _validate_intent(
        ownership,
        expected_ownership,
        holder_entity_id=holder_entity_id,
        container_id=container_id,
        location_id=location_id,
    )
    assign = ownership == "assign_to_holder"
    ctx = _begin(
        connection,
        world_id=world_id,
        timeline_id=timeline_id,
        campaign_id=campaign_id,
        item_id=item_id,
        others=(holder_entity_id, container_id, location_id),
        expected=expected,
        expected_ownership=expected_ownership,
        with_ownership=assign,
        advisory=(None if container_id is None else f"campaign.item_containment:{campaign_id}"),
        actor_user_id=actor_user_id,
    )
    _require_live(ctx)
    _check_destination(
        connection,
        ctx=ctx,
        holder_id=holder_entity_id,
        container_id=container_id,
        location_id=location_id,
    )
    new = _Entry(None, holder_entity_id, container_id, location_id)
    if ctx.entry.inventory_entry_id is not None and ctx.entry.place() == new.place():
        raise ItemOperationInvalidError("the item is already there")
    if ctx.entry.holder_entity_id != holder_entity_id:
        if ctx.state.is_equipped:
            raise ItemEquippedError(f"item {item_id} is equipped")
        if ctx.attunement_id is not None:
            raise ItemAttunedError(f"item {item_id} is attuned")
    event_id = _record(
        ctx,
        "transfer",
        time_id=time_id,
        session_id=session_id,
        note=note,
        participants=participants
        or (
            (EventParticipant(entity_id=holder_entity_id, role_code="beneficiary"),)
            if holder_entity_id is not None
            else ()
        ),
        cause_interaction_id=cause_interaction_id,
        cause_event_id=cause_event_id,
    )
    before = ctx.state.snapshot()
    previous_place = ctx.entry.place()
    entry_id = _write_place(ctx, event_id, time_id, new)
    owner_id: uuid.UUID | None = None
    owner_diff: dict[str, object] | None = None
    if assign and holder_entity_id is not None and holder_entity_id != ctx.owner:
        previous_owner = ctx.owner
        owner_id = _write_owner(ctx, event_id, time_id, holder_entity_id)
        owner_diff = dict(
            diff_fields(
                {"owner_entity_id": _text(previous_owner)},
                {"owner_entity_id": str(holder_entity_id)},
            )
        )
    _write_state(ctx, event_id, time_id, before)
    return _result(
        ctx,
        event_id,
        "transfer",
        dict(previous_place),
        dict(new.place()),
        entry_id,
        owner_id,
        owner_diff,
    )


# --- public operations -------------------------------------------------------------------------


def _scope_and_time(
    connection: Connection,
    *,
    campaign_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    world_time_id: uuid.UUID | None,
    session_id: uuid.UUID | None,
    plan: AuthorizationPlan,
) -> tuple[OperationScope, uuid.UUID]:
    scope = lock_operation_scope(
        connection, campaign_id=campaign_id, actor_user_id=actor_user_id, plan=plan
    )
    validate_session_campaign(connection, campaign_id=campaign_id, session_id=session_id)
    return scope, time_or_clock(connection, scope, world_time_id)


def award_item(
    connection: Connection,
    *,
    campaign_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    item_instance_id: uuid.UUID,
    holder_entity_id: uuid.UUID,
    expected_last_event_id: uuid.UUID | None,
    ownership: OwnershipIntent,
    expected_ownership_event_id: Token = UNSET,
    quantity: int = 1,
    world_time_id: uuid.UUID | None = None,
    session_id: uuid.UUID | None = None,
    note: str | None = None,
    plan: AuthorizationPlan,
) -> ItemOperationResult:
    amount = normalize_quantity(quantity)
    details = normalize_description(note)
    _validate_intent(ownership, expected_ownership_event_id, holder_entity_id=holder_entity_id)
    assign = ownership == "assign_to_holder"
    scope, time_id = _scope_and_time(
        connection,
        campaign_id=campaign_id,
        actor_user_id=actor_user_id,
        world_time_id=world_time_id,
        session_id=session_id,
        plan=plan,
    )
    ctx = _begin(
        connection,
        world_id=scope.world_id,
        timeline_id=scope.timeline_id,
        campaign_id=campaign_id,
        item_id=item_instance_id,
        others=(holder_entity_id,),
        expected=expected_last_event_id,
        expected_ownership=expected_ownership_event_id,
        with_ownership=assign,
        actor_user_id=actor_user_id,
    )
    _require_live(ctx)
    if ctx.entry.is_placed:
        raise ItemAlreadyPlacedError(f"item {item_instance_id} is already placed")
    _require_world_entity(connection, scope.world_id, holder_entity_id, HOLDER_TYPE_CODES)
    event_id = _record(
        ctx,
        "award",
        time_id=time_id,
        session_id=session_id,
        note=details,
        participants=(EventParticipant(entity_id=holder_entity_id, role_code="beneficiary"),),
    )
    before = ctx.state.snapshot()
    ctx.state.quantity = amount
    entry_id = _write_place(ctx, event_id, time_id, _Entry(None, holder_entity_id))
    owner_id: uuid.UUID | None = None
    owner_diff: dict[str, object] | None = None
    if assign and holder_entity_id != ctx.owner:
        previous_owner = ctx.owner
        owner_id = _write_owner(ctx, event_id, time_id, holder_entity_id)
        owner_diff = dict(
            diff_fields(
                {"owner_entity_id": _text(previous_owner)},
                {"owner_entity_id": str(holder_entity_id)},
            )
        )
    _write_state(ctx, event_id, time_id, before)
    return _result(
        ctx,
        event_id,
        "award",
        {"holder_entity_id": None, "quantity": before["quantity"]},
        {"holder_entity_id": str(holder_entity_id), "quantity": amount},
        entry_id,
        owner_id,
        owner_diff,
    )


def change_item_ownership(
    connection: Connection,
    *,
    campaign_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    item_instance_id: uuid.UUID,
    owner_entity_id: uuid.UUID | None,
    expected_ownership_event_id: uuid.UUID | None,
    world_time_id: uuid.UUID | None = None,
    session_id: uuid.UUID | None = None,
    note: str | None = None,
    plan: AuthorizationPlan,
) -> ItemOperationResult:
    """Change the item's shared legal owner, and nothing else (ADR 0021 section 3.9, T37).

    Records one `item_ownership_changed` event and one `item_ownership` effect and upserts
    `campaign.item_ownership` with the event as its token. It checks only the ownership token, never reads
    or writes possession, item state, attunement or the item's mechanical token, and never calls
    `_write_state`. `None` records the item as unowned."""
    details = normalize_description(note)
    scope, time_id = _scope_and_time(
        connection,
        campaign_id=campaign_id,
        actor_user_id=actor_user_id,
        world_time_id=world_time_id,
        session_id=session_id,
        plan=plan,
    )
    ctx = _begin(
        connection,
        world_id=scope.world_id,
        timeline_id=scope.timeline_id,
        campaign_id=campaign_id,
        item_id=item_instance_id,
        others=(owner_entity_id,),
        expected_ownership=expected_ownership_event_id,
        with_ownership=True,
        with_mechanics=False,
        actor_user_id=actor_user_id,
    )
    if owner_entity_id is not None:
        _require_world_entity(connection, scope.world_id, owner_entity_id, OWNER_TYPE_CODES)
    if ctx.owner == owner_entity_id:
        raise ItemOperationInvalidError("the item is already owned that way")
    previous_owner = ctx.owner
    event_id = _record(
        ctx,
        "change_ownership",
        time_id=time_id,
        session_id=session_id,
        note=details,
        participants=(
            ()
            if owner_entity_id is None
            else (EventParticipant(entity_id=owner_entity_id, role_code="beneficiary"),)
        ),
    )
    owner_id = _write_owner(ctx, event_id, time_id, owner_entity_id)
    owner_diff: dict[str, object] = dict(
        diff_fields(
            {"owner_entity_id": _text(previous_owner)},
            {"owner_entity_id": _text(owner_entity_id)},
        )
    )
    return ItemOperationResult(
        item_instance_id=item_instance_id,
        world_id=ctx.world_id,
        event_id=event_id,
        operation="change_ownership",
        ownership_record_id=owner_id,
        ownership_changed_fields=owner_diff,
    )


def _state_operation(
    connection: Connection,
    *,
    operation: str,
    campaign_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    item_instance_id: uuid.UUID,
    expected_last_event_id: uuid.UUID | None,
    world_time_id: uuid.UUID | None,
    session_id: uuid.UUID | None,
    note: str | None,
    amount: int | None = None,
    plan: AuthorizationPlan,
) -> ItemOperationResult:
    details = normalize_description(note)
    count = normalize_quantity(amount) if operation == "consume" and amount is not None else None
    points = (
        normalize_percentage_amount(amount)
        if operation in ("damage", "repair") and amount is not None
        else None
    )
    scope, time_id = _scope_and_time(
        connection,
        campaign_id=campaign_id,
        actor_user_id=actor_user_id,
        world_time_id=world_time_id,
        session_id=session_id,
        plan=plan,
    )
    return _state_operation_impl(
        connection,
        operation=operation,
        world_id=scope.world_id,
        timeline_id=scope.timeline_id,
        campaign_id=campaign_id,
        actor_user_id=actor_user_id,
        item_instance_id=item_instance_id,
        expected_last_event_id=expected_last_event_id,
        time_id=time_id,
        session_id=session_id,
        details=details,
        count=count,
        points=points,
    )


def _state_operation_impl(
    connection: Connection,
    *,
    operation: str,
    world_id: uuid.UUID,
    timeline_id: uuid.UUID,
    campaign_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    item_instance_id: uuid.UUID,
    expected_last_event_id: uuid.UUID | None,
    time_id: uuid.UUID,
    session_id: uuid.UUID | None,
    details: str | None,
    count: int | None = None,
    points: int | None = None,
    required_holder_id: uuid.UUID | None = None,
) -> ItemOperationResult:
    """The shared state-operation implementation (P15-C20-S03-T01): the caller has already taken its scope, checked
    the session and resolved the time, and normalized the note and amount. It takes no authorization scope itself.
    `required_holder_id` (controller intents only) must hold the item directly in the route campaign; `_begin` checks it
    under the item locks before the token compare."""
    ctx = _begin(
        connection,
        world_id=world_id,
        timeline_id=timeline_id,
        campaign_id=campaign_id,
        item_id=item_instance_id,
        expected=expected_last_event_id,
        actor_user_id=actor_user_id,
        required_holder_id=required_holder_id,
    )
    _require_live(ctx)
    s = ctx.state
    before = s.snapshot()
    participants: tuple[EventParticipant, ...] = ()

    if operation in ("equip", "unequip"):
        if ctx.entry.holder_entity_id is None:
            raise ItemNotHeldError(f"item {item_instance_id} is not carried")
        if s.is_equipped == (operation == "equip"):
            raise ItemOperationInvalidError(f"item is already {operation}ped")
        s.is_equipped = operation == "equip"
        participants = (EventParticipant(entity_id=ctx.entry.holder_entity_id, role_code="actor"),)
    elif operation == "consume":
        used = count or 1
        if used > s.quantity:
            raise ItemOperationInvalidError("there is not that much to use")
        s.quantity -= used
        if s.quantity == 0:
            if ctx.attunement_id is not None:
                raise ItemAttunedError(f"item {item_instance_id} is attuned")
            s.is_destroyed = True
            s.is_equipped = False
    elif operation == "damage":
        current = 100 if s.condition_percentage is None else s.condition_percentage
        if current == 0:
            raise ItemOperationInvalidError("the item cannot be damaged further")
        s.condition_percentage = max(0, current - (points or 0))
    elif operation == "repair":
        current = 100 if s.condition_percentage is None else s.condition_percentage
        if current == 100:
            raise ItemOperationInvalidError("the item is not damaged")
        s.condition_percentage = min(100, current + (points or 0))
    elif operation == "destroy":
        if ctx.attunement_id is not None:
            raise ItemAttunedError(f"item {item_instance_id} is attuned")
        s.is_destroyed = True
        s.is_equipped = False
    else:  # pragma: no cover - the callers below fix the operation names
        raise ValueError(operation)

    event_id = _record(
        ctx,
        operation,
        time_id=time_id,
        session_id=session_id,
        note=details,
        participants=participants,
    )
    _write_state(ctx, event_id, time_id, before)
    return _result(ctx, event_id, operation, dict(before), dict(s.snapshot()))


def equip_item(
    connection: Connection, *, plan: AuthorizationPlan, **kwargs: Any
) -> ItemOperationResult:
    return _state_operation(connection, operation="equip", **kwargs, plan=plan)


def unequip_item(
    connection: Connection, *, plan: AuthorizationPlan, **kwargs: Any
) -> ItemOperationResult:
    return _state_operation(connection, operation="unequip", **kwargs, plan=plan)


def consume_item(
    connection: Connection, *, plan: AuthorizationPlan, **kwargs: Any
) -> ItemOperationResult:
    return _state_operation(connection, operation="consume", **kwargs, plan=plan)


def damage_item(
    connection: Connection, *, plan: AuthorizationPlan, **kwargs: Any
) -> ItemOperationResult:
    return _state_operation(connection, operation="damage", **kwargs, plan=plan)


def repair_item(
    connection: Connection, *, plan: AuthorizationPlan, **kwargs: Any
) -> ItemOperationResult:
    return _state_operation(connection, operation="repair", **kwargs, plan=plan)


def destroy_item(
    connection: Connection, *, plan: AuthorizationPlan, **kwargs: Any
) -> ItemOperationResult:
    return _state_operation(connection, operation="destroy", **kwargs, plan=plan)


def attune_item(
    connection: Connection,
    *,
    campaign_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    item_instance_id: uuid.UUID,
    character_id: uuid.UUID,
    expected_last_event_id: uuid.UUID | None,
    world_time_id: uuid.UUID | None = None,
    session_id: uuid.UUID | None = None,
    note: str | None = None,
    plan: AuthorizationPlan,
) -> ItemOperationResult:
    details = normalize_description(note)
    scope, time_id = _scope_and_time(
        connection,
        campaign_id=campaign_id,
        actor_user_id=actor_user_id,
        world_time_id=world_time_id,
        session_id=session_id,
        plan=plan,
    )
    return _attune_item_impl(
        connection,
        world_id=scope.world_id,
        timeline_id=scope.timeline_id,
        campaign_id=campaign_id,
        actor_user_id=actor_user_id,
        item_instance_id=item_instance_id,
        character_id=character_id,
        expected_last_event_id=expected_last_event_id,
        time_id=time_id,
        session_id=session_id,
        details=details,
    )


def _attune_item_impl(
    connection: Connection,
    *,
    world_id: uuid.UUID,
    timeline_id: uuid.UUID,
    campaign_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    item_instance_id: uuid.UUID,
    character_id: uuid.UUID,
    expected_last_event_id: uuid.UUID | None,
    time_id: uuid.UUID,
    session_id: uuid.UUID | None,
    details: str | None,
    required_holder_id: uuid.UUID | None = None,
    required_identified_knower_id: uuid.UUID | None = None,
) -> ItemOperationResult:
    """The shared attune implementation (P15-C20-S03-T01), after the caller's scope, session check and time. It begins
    with the ED-12 check and the per-(campaign, character) advisory lock, exactly where the public command ran them.

    `required_identified_knower_id` (controller intents only, F-S03-1) must have fully identified the item: checked
    right after `_begin`, so under the item instance `FOR UPDATE` and after the holder check and the token compare, and
    before any other refusal or write. Canonical callers pass none."""
    # ED-12: the item's definition must belong to the campaign's ruleset version. Checked after the scope
    # lock and before any advisory or row lock or write; the message names no other campaign.
    mismatched = connection.execute(
        text("""
            SELECT d.ruleset_version_id IS DISTINCT FROM c.ruleset_version_id
            FROM world.item_instances ii
            JOIN rules.item_definitions d ON d.item_definition_id = ii.item_definition_id
            JOIN campaign.campaigns c ON c.campaign_id = :camp
            WHERE ii.item_instance_id = :i
        """),
        {"camp": campaign_id, "i": item_instance_id},
    ).scalar()
    if mismatched:
        raise ItemDefinitionVersionMismatchError(
            f"item {item_instance_id} is defined under another ruleset version"
        )
    # Serialize one character's attunements in this campaign (the three-item limit) before any row lock.
    connection.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"),
        {"k": f"campaign.item_attunement:{campaign_id}:{character_id}"},
    )
    ctx = _begin(
        connection,
        world_id=world_id,
        timeline_id=timeline_id,
        campaign_id=campaign_id,
        item_id=item_instance_id,
        others=(character_id,),
        expected=expected_last_event_id,
        actor_user_id=actor_user_id,
        required_holder_id=required_holder_id,
    )
    # F-S03-1: the authoritative C20-R13 check. `_begin` holds the item instance `FOR UPDATE`, which an identification
    # write takes before its identification row, so a downgrade either committed before this read (and is seen here) or
    # waits until this transaction ends. No new lock: the order stays item instance, then (writer) identification row.
    if required_identified_knower_id is not None:
        require_full_identification(
            connection,
            timeline_id=timeline_id,
            knower_id=required_identified_knower_id,
            item_instance_id=item_instance_id,
        )
    _require_live(ctx)
    _require_world_entity(connection, world_id, character_id, HOLDER_TYPE_CODES)
    if not ctx.requires_attunement or ctx.attunement_id is not None:
        raise AttunementNotAllowedError(f"item {item_instance_id} cannot be attuned")
    if ctx.entry.holder_entity_id != character_id:
        raise ItemNotHeldError(f"item {item_instance_id} is not carried by {character_id}")
    active = connection.execute(
        text("""
            SELECT count(*) FROM campaign.campaign_item_attunements
            WHERE campaign_id = :camp AND character_id = :c AND broken_world_time_id IS NULL
        """),
        {"camp": campaign_id, "c": character_id},
    ).scalar()
    if int(active or 0) >= MAX_ATTUNEMENTS_PER_CHARACTER:
        raise AttunementNotAllowedError(f"character {character_id} is at the attunement limit")
    event_id = _record(
        ctx,
        "attune",
        time_id=time_id,
        session_id=session_id,
        note=details,
        participants=(EventParticipant(entity_id=character_id, role_code="actor"),),
    )
    before = ctx.state.snapshot()
    connection.execute(
        text("""
            INSERT INTO campaign.campaign_item_attunements
                (campaign_id, timeline_id, item_instance_id, character_id, attuned_world_time_id,
                 last_event_id)
            VALUES (:camp, :t, :i, :c, :w, :e)
        """),
        {
            "camp": campaign_id,
            "t": timeline_id,
            "i": item_instance_id,
            "c": character_id,
            "w": time_id,
            "e": event_id,
        },
    )
    _effect(
        ctx,
        event_id=event_id,
        time_id=time_id,
        component="item_attuned",
        previous=None,
        new={"character_id": str(character_id)},
    )
    _write_state(ctx, event_id, time_id, before)
    return _result(
        ctx,
        event_id,
        "attune",
        {"attuned_character_id": None},
        {"attuned_character_id": str(character_id)},
    )


def end_item_attunement(
    connection: Connection,
    *,
    campaign_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    item_instance_id: uuid.UUID,
    expected_last_event_id: uuid.UUID | None,
    world_time_id: uuid.UUID | None = None,
    session_id: uuid.UUID | None = None,
    note: str | None = None,
    plan: AuthorizationPlan,
) -> ItemOperationResult:
    details = normalize_description(note)
    scope, time_id = _scope_and_time(
        connection,
        campaign_id=campaign_id,
        actor_user_id=actor_user_id,
        world_time_id=world_time_id,
        session_id=session_id,
        plan=plan,
    )
    return _end_item_attunement_impl(
        connection,
        world_id=scope.world_id,
        timeline_id=scope.timeline_id,
        campaign_id=campaign_id,
        actor_user_id=actor_user_id,
        item_instance_id=item_instance_id,
        expected_last_event_id=expected_last_event_id,
        time_id=time_id,
        session_id=session_id,
        details=details,
    )


def _end_item_attunement_impl(
    connection: Connection,
    *,
    world_id: uuid.UUID,
    timeline_id: uuid.UUID,
    campaign_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    item_instance_id: uuid.UUID,
    expected_last_event_id: uuid.UUID | None,
    time_id: uuid.UUID,
    session_id: uuid.UUID | None,
    details: str | None,
    required_holder_id: uuid.UUID | None = None,
    required_attuned_character_id: uuid.UUID | None = None,
) -> ItemOperationResult:
    """The shared end-attunement implementation (P15-C20-S03-T01), after the caller's scope, session check and time.
    `required_attuned_character_id` (controller intents only): the open attunement must be that character's, otherwise
    the same refusal as an item that is not attuned."""
    ctx = _begin(
        connection,
        world_id=world_id,
        timeline_id=timeline_id,
        campaign_id=campaign_id,
        item_id=item_instance_id,
        expected=expected_last_event_id,
        actor_user_id=actor_user_id,
        required_holder_id=required_holder_id,
    )
    if (
        ctx.attunement_id is None
        or ctx.attuned_character_id is None
        or (
            required_attuned_character_id is not None
            and ctx.attuned_character_id != required_attuned_character_id
        )
    ):
        raise AttunementNotAllowedError(f"item {item_instance_id} is not attuned")
    ordered = connection.execute(
        text("""
            SELECT (SELECT sort_key FROM core.world_times WHERE world_time_id = :end)
                   >  (SELECT sort_key FROM core.world_times wt
                       JOIN campaign.campaign_item_attunements a
                            ON a.attuned_world_time_id = wt.world_time_id
                       WHERE a.campaign_item_attunement_id = :a)
        """),
        {"end": time_id, "a": ctx.attunement_id},
    ).scalar()
    if ordered is False:
        raise ItemOperationInvalidError("the attunement must end after it began")
    character_id = ctx.attuned_character_id
    event_id = _record(
        ctx,
        "end_attunement",
        time_id=time_id,
        session_id=session_id,
        note=details,
        participants=(EventParticipant(entity_id=character_id, role_code="actor"),),
    )
    before = ctx.state.snapshot()
    connection.execute(
        text("""
            UPDATE campaign.campaign_item_attunements
            SET broken_world_time_id = :w, last_event_id = :e
            WHERE campaign_item_attunement_id = :a
        """),
        {"w": time_id, "e": event_id, "a": ctx.attunement_id},
    )
    _effect(
        ctx,
        event_id=event_id,
        time_id=time_id,
        component="item_attunement_ended",
        previous={"character_id": str(character_id)},
        new=None,
    )
    _write_state(ctx, event_id, time_id, before)
    return _result(
        ctx,
        event_id,
        "end_attunement",
        {"attuned_character_id": str(character_id)},
        {"attuned_character_id": None},
    )
