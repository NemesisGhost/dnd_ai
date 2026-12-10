"""The ownership intent has no default anywhere it is decided (P15-C19-S01-T01, O1; ADR 0021 R19-12, T51).

A caller that forgets the intent must fail loudly (a `TypeError`), never inherit "make the holder the owner". The
retired `set_owner` and `transfer_ownership` switches, whose defaults caused that, are gone from every request.
"""

import inspect

import pytest

from dnd_ai.api.item_authoring import AwardRequest, ChangeOwnershipRequest
from dnd_ai.api.items import TransferItemPossessionRequest
from dnd_ai.commands.item_operations import award_item, change_item_ownership, transfer_in_context
from dnd_ai.commands.items import _transfer_item_possession_impl, transfer_item_possession


@pytest.mark.parametrize(
    "command",
    [award_item, transfer_in_context, _transfer_item_possession_impl, transfer_item_possession],
)
def test_the_intent_and_the_item_token_are_keyword_only_with_no_default(command) -> None:  # type: ignore[no-untyped-def]
    parameters = inspect.signature(command).parameters
    for name in (
        "ownership",
        "expected_last_event_id" if command is not transfer_in_context else "expected",
    ):
        parameter = parameters[name]
        assert parameter.kind is inspect.Parameter.KEYWORD_ONLY, (command.__name__, name)
        assert parameter.default is inspect.Parameter.empty, (command.__name__, name)


def test_change_item_ownership_requires_its_token_and_owner() -> None:
    parameters = inspect.signature(change_item_ownership).parameters
    for name in ("owner_entity_id", "expected_ownership_event_id"):
        assert parameters[name].kind is inspect.Parameter.KEYWORD_ONLY
        assert parameters[name].default is inspect.Parameter.empty


def test_a_missing_intent_is_a_type_error() -> None:
    with pytest.raises(TypeError, match="ownership"):
        transfer_in_context(  # type: ignore[call-arg]
            None,  # type: ignore[arg-type]
            world_id=None,  # type: ignore[arg-type]
            timeline_id=None,  # type: ignore[arg-type]
            campaign_id=None,
            item_id=None,  # type: ignore[arg-type]
            time_id=None,  # type: ignore[arg-type]
            holder_entity_id=None,
            container_id=None,
            location_id=None,
            expected=None,
        )


def test_the_retired_ownership_switches_are_gone_from_every_request() -> None:
    for model in (AwardRequest, TransferItemPossessionRequest):
        fields = model.model_fields
        assert "set_owner" not in fields and "transfer_ownership" not in fields
        assert "ownership" in fields and "expected_ownership_event_id" in fields
    assert TransferItemPossessionRequest.model_fields["expected_last_event_id"].is_required()
    assert ChangeOwnershipRequest.model_fields["expected_ownership_event_id"].is_required()
    assert ChangeOwnershipRequest.model_fields["owner_entity_id"].is_required()
