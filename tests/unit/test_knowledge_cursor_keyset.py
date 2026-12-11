"""Pure unit tests for `dnd_ai.api.knowledge.knowledge_cursor_keyset`, the digest that binds a
Knowledge cursor to its whole request scope (P15-C21 plan section 5.3). No database."""

import re
import uuid
from typing import Any

import pytest

from dnd_ai.api.knowledge import knowledge_cursor_keyset

pytestmark = pytest.mark.unit

_CAMPAIGN = uuid.UUID("11111111-1111-1111-1111-111111111111")
_CHARACTER = uuid.UUID("22222222-2222-2222-2222-222222222222")
_PARTY = uuid.UUID("33333333-3333-3333-3333-333333333333")


def _keyset(**changes: Any) -> str:
    scope: dict[str, Any] = {
        "base": "knowledge_by_statement",
        "surface": ("list",),
        "campaign_id": _CAMPAIGN,
        "view": "known",
        "character_id": None,
        "party_id": None,
        "q": None,
        "type": None,
        "include_public": True,
        "lifecycle": "active",
        "publication": None,
    }
    scope.update(changes)
    return knowledge_cursor_keyset(**scope)


def test_the_name_is_the_sort_family_a_version_and_sixteen_hex_characters() -> None:
    assert re.fullmatch(r"knowledge_by_statement:v2:[0-9a-f]{16}", _keyset())
    assert re.fullmatch(r"knowledge_recent:v2:[0-9a-f]{16}", _keyset(base="knowledge_recent"))


def test_the_same_request_scope_always_gives_the_same_name() -> None:
    assert _keyset() == _keyset()
    assert _keyset(character_id=_CHARACTER, party_id=_PARTY) == _keyset(
        party_id=_PARTY, character_id=_CHARACTER
    )


@pytest.mark.parametrize(
    "change",
    [
        {"surface": ("preview", "44444444-4444-4444-4444-444444444444")},
        {"campaign_id": uuid.UUID("55555555-5555-5555-5555-555555555555")},
        {"view": "rumors"},
        {"character_id": _CHARACTER},
        {"party_id": _PARTY},
        {"q": "bridge"},
        {"type": "fact"},
        {"include_public": False},
        {"lifecycle": "archived"},
        {"lifecycle": "all"},
        {"publication": "published"},
        {"publication": "unpublished"},
        {"base": "knowledge_recent"},
    ],
)
def test_every_part_of_the_request_scope_changes_the_name(change: dict[str, Any]) -> None:
    assert _keyset(**change) != _keyset()


def test_two_different_previewed_subjects_do_not_share_a_name() -> None:
    first = _keyset(surface=("preview", "a"))
    assert first != _keyset(surface=("preview", "b"))
    assert first != _keyset()


def test_an_empty_search_term_is_the_same_scope_as_none() -> None:
    assert _keyset(q="") == _keyset(q=None)
    assert _keyset(q=" ") != _keyset(q=None)


def test_the_name_reads_only_the_request_scope() -> None:
    """No user, role or authorization result is an input: the signature carries none, so a cursor
    can neither grant nor withhold anything. (A new keyword would have to be added here and to the
    digest, which this test and review would catch.)"""
    import inspect

    assert set(inspect.signature(knowledge_cursor_keyset).parameters) == {
        "base",
        "surface",
        "campaign_id",
        "view",
        "character_id",
        "party_id",
        "q",
        "type",
        "include_public",
        "lifecycle",
        "publication",
    }
