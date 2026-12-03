"""The controller edit's stored receipt keeps `changed_fields` only as validated D13 field codes (C12 review F1).

The shared `replay_body` filter keeps ids, flags and numbers, so the edit route adds its own `changed_fields` back to
the receipt, and only through `player_profile_receipt_codes`: a list whose every item is one of the eleven codes in
`PLAYER_PROFILE_FIELDS`, kept in order. Anything else (profile text, an unknown or non-string item, a duplicate, a
non-list) is not stored at all, so a receipt can never carry a value or an arbitrary string.
"""

import pytest

from dnd_ai.domain.player_profiles import PLAYER_PROFILE_FIELDS, player_profile_receipt_codes

pytestmark = pytest.mark.unit


def test_a_list_of_known_codes_is_kept_in_order() -> None:
    assert player_profile_receipt_codes([]) == []
    assert player_profile_receipt_codes(["goals", "personality"]) == ["goals", "personality"]
    assert player_profile_receipt_codes(list(PLAYER_PROFILE_FIELDS)) == list(PLAYER_PROFILE_FIELDS)
    assert player_profile_receipt_codes(("fears",)) == ["fears"]


@pytest.mark.parametrize(
    "value",
    [
        None,
        "personality",  # a string is not a list of codes
        ["personality", "Keeps every promise"],  # profile text beside a code
        ["character_id"],  # a key that is not a D13 field
        ["Personality"],  # codes are exact
        ["goals", "goals"],  # a code at most once
        [1],
        [None],
        {"personality": "x"},
    ],
)
def test_anything_but_a_list_of_distinct_known_codes_is_not_stored(value: object) -> None:
    assert player_profile_receipt_codes(value) is None
