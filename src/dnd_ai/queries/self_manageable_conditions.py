"""The campaign's current self-manageable condition designations (P15-C20-S02-T02; plan §4.1.3, C20-R11).

A read of the campaign's own rule: the designations with no `ended_at`, sorted by name. It names only rules reference
data (the condition's id, code and display name) and never another campaign's rows.
"""

import uuid
from dataclasses import dataclass

from sqlalchemy import Connection, text


@dataclass(frozen=True)
class SelfManageableConditionView:
    condition_id: uuid.UUID
    code: str
    name: str


def list_self_manageable_conditions(
    connection: Connection, *, campaign_id: uuid.UUID
) -> list[SelfManageableConditionView]:
    rows = connection.execute(
        text("""
            SELECT d.condition_id, c.code, c.display_name
            FROM campaign.campaign_self_manageable_conditions d
            JOIN rules.conditions c ON c.condition_id = d.condition_id
            WHERE d.campaign_id = :campaign AND d.ended_at IS NULL
            ORDER BY c.display_name, c.code
        """),
        {"campaign": campaign_id},
    ).mappings()
    return [
        SelfManageableConditionView(
            condition_id=row["condition_id"], code=row["code"], name=row["display_name"]
        )
        for row in rows
    ]
