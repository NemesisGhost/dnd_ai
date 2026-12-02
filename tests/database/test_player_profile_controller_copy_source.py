# ruff: noqa: F811 - the imported fixtures are used by parameter name
"""A controller who also holds reveal authority and fails the GM read (P15-C12-S01-T01, plan section 2.9, A7).

The A5b source rule withholds copied player-profile text from a caller who fails the profile read. The controller
branch is now part of that read, so a reveal-holding GM with a `canon.edit` deny on the character, who is also a live
controller of it, is no longer withheld from the copied text. This sits beside the A5b restriction tests because it
needs their cast (the Gate's second owner, a copied draft field); the copy itself stays a GM operation.
"""

import uuid
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.database.test_campaign_owner_gate import (  # noqa: F401 - fixtures used by name
    Gate,
    client_factory,
    g,
)
from tests.database.test_character_public_profile_api import (
    body as public_body,
)
from tests.database.test_character_public_profile_api import (
    code as public_code,
)
from tests.database.test_character_public_profile_api import (
    read as public_read,
)
from tests.database.test_character_public_profile_api import (
    save as public_save,
)
from tests.database.test_character_public_profile_restrictions import npc  # noqa: F401
from tests.database.test_character_reveal_delegation import (  # noqa: F401 - fixtures used by name
    Members,
    m,
)
from tests.database.test_player_profile_provenance_restrictions import (  # noqa: F401 - fixtures used by name
    copy_in,
    source,
)
from tests.factories import lookup_id, make_control_assignment, make_resource_grant

pytestmark = pytest.mark.database

Factory = Callable[[uuid.UUID], TestClient]


def url(campaign: uuid.UUID, character: uuid.UUID) -> str:
    return f"/campaigns/{campaign}/characters/{character}/player-profile"


def test_a_reveal_holding_gm_who_controls_the_character_is_no_longer_withheld_from_copied_text(
    client_factory: Factory,
    postgres_engine: Any,
    g: Gate,
    npc: uuid.UUID,
    source: dict[str, str],
) -> None:
    """The second owner holds reveal authority and, with a `canon.edit` deny on the character, fails the GM read of the
    profile, so copied profile text is withheld from them (the existing A5b rule). A live control assignment of the
    character gives the controller branch back, so the same text is no longer withheld and the draft may be released.
    The copy itself stays a GM operation."""
    created = public_save(
        client_factory,
        g.o1_user_id,
        g,
        npc,
        {"expected_row_version": None, "public_summary": "AUTHORED-SUMMARY-A7"},
    )
    assert public_code(created) == 201, public_body(created)
    assert copy_in(postgres_engine, g, npc, "public_appearance", "personality") == 2
    with postgres_engine.begin() as c:
        make_resource_grant(
            c,
            g.campaign_id,
            lookup_id(c, "security", "capabilities", "capability_id", "canon.edit"),
            timeline_id=g.timeline_id,
            grantee_campaign_membership_id=g.o2,
            effect="deny",
            entity_id=npc,
        )

    def draft() -> dict[str, Any]:
        response = public_read(client_factory, g.o2_user_id, g, npc)
        assert public_code(response) == 200, public_body(response)
        return dict(public_body(response))

    before = draft()
    assert before["draft"]["public_appearance_withheld"] is True
    assert before["draft"]["public_appearance"] is None and before["can_release"] is False
    with postgres_engine.begin() as c:
        make_control_assignment(c, g.o2, npc, "co_controller", "ongoing", campaign_id=g.campaign_id)
    after = draft()
    assert after["draft"]["public_appearance_withheld"] is False
    assert after["draft"]["public_appearance"] == source["personality"]
    assert after["can_release"] is True
    # The profile read itself needs no role: o2 now reads the profile as a controller, with the deny in place.
    response = _get(client_factory, g.o2_user_id, url(g.campaign_id, npc))
    assert response.status_code == 200 and response.json()["profile"]["fields"] == source


def _get(factory: Factory, user: uuid.UUID, path: str) -> Any:
    with factory(user) as client:
        return client.get(path)
