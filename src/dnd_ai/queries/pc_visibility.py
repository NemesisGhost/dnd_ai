"""Player-character read visibility, decided inside the statement that discloses (P15-C13-S02-T03 correction F-3, C-3).

`lifecycle_hidden_entity_ids` computes the set of lifecycle-managed entities a caller may not see, in its own statement.
For every record type but one that is coherent enough: what hides an unpublished definition from a caller is the
caller's campaign and world authority, judged by the request's own checks. A **player character** also depends on its
own facts (origin, canon status, live delegations to the route campaign; ADR 0021 §4.4, OD-C13-2), which another
transaction can change between that set's statement and the statement that reads the character's card, count, name or
detail. A revoked delegation would then still disclose a draft.

`PcGate` closes that gap. It is a SQL boolean a disclosing statement embeds: TRUE exactly when the row it is applied to is
a player character this caller may not see in the given mode, judged **in that statement** from

- the caller's campaign capability and world `world.canon.read_private`, read by the established R01 authority statement
  (`dnd_ai.domain.access.build_authority_statement`), embedded as uncorrelated subqueries (evaluated once per
  statement, in its snapshot; no lock), with every expiry judged at the disclosing statement's start
  (`STATEMENT_INSTANT`, `statement_timestamp()`): one instant shared by every embedded copy (correction D-5);
- the row's origin, canon and lifecycle status and live delegations, read by correlated subqueries of the same
  statement.

The visibility rule itself is one SQL text, shared with `lifecycle_hidden_entity_ids` (`character_ok_sql`, `hidden_sql`),
so the two can never disagree. The world capability is derived from the role vocabulary by
`dnd_ai.domain.world_authority.capabilities_for_roles` (the sets below), pinned against it by a unit test. A change
committed after the statement does not retract what it returned (READ COMMITTED statement ordering).
"""

import re
import uuid
from dataclasses import dataclass
from typing import Any, Final, Literal

from dnd_ai.domain.access import STATEMENT_INSTANT, build_authority_statement
from dnd_ai.domain.authoring_responsibility import NEVER_PUBLISHED_STATUSES
from dnd_ai.domain.system_authority import (
    SYSTEM_ROLE_CODES,
    WORLD_ADMINISTER,
    capabilities_for_system_roles,
)
from dnd_ai.domain.world_authority import (
    WORLD_CANON_READ_PRIVATE,
    WORLD_ROLE_CODES,
    capabilities_for_roles,
)

REFERENCE_VISIBLE_CANON_STATUSES: Final = ("canon", "superseded", "deprecated")

#: The world roles, and the use-grant and administration sources, that confer `world.canon.read_private`
#: (from `capabilities_for_roles`, the one world-capability policy).
READ_PRIVATE_WORLD_ROLES: Final = tuple(
    sorted(
        role
        for role in WORLD_ROLE_CODES
        if WORLD_CANON_READ_PRIVATE
        in capabilities_for_roles(frozenset({role}), has_use_grant=False, may_administer=False)
    )
)
READ_PRIVATE_BY_USE_GRANT: Final = WORLD_CANON_READ_PRIVATE in capabilities_for_roles(
    frozenset(), has_use_grant=True, may_administer=False
)
READ_PRIVATE_BY_ADMINISTRATION: Final = WORLD_CANON_READ_PRIVATE in capabilities_for_roles(
    frozenset(), has_use_grant=False, may_administer=True
)
#: The system roles that confer world administration (`capabilities_for_system_roles`, as the snapshot derives it).
ADMINISTERING_SYSTEM_ROLES: Final = tuple(
    sorted(
        role
        for role in SYSTEM_ROLE_CODES
        if WORLD_ADMINISTER
        in capabilities_for_system_roles(frozenset({role}), allow_in_app_admin_grant=False)
    )
)


def character_ok_sql(
    *,
    e: str,
    cs_code: str,
    origin: str,
    campaign_can_edit: str,
    can_edit: str,
    campaign_id: str,
    never_published: str,
) -> str:
    """Whether a player character row `e` shows its unpublished versions to this caller (the private-read rule of
    `decide_player_character_action`). `can_edit` is campaign capability **and** world private read."""
    pending = f"({origin} IS NOT NULL AND {cs_code} = ANY({never_published}))"
    return f"""COALESCE({campaign_can_edit} AND (
            ({pending} AND {origin} = {campaign_id})
            OR ({pending} AND {origin} <> {campaign_id}
                AND {cs_code} <> 'draft' AND {can_edit})
            OR (NOT {pending} AND (
                {can_edit}
                OR EXISTS (
                    SELECT 1 FROM character.character_authoring_delegations d
                    WHERE d.character_id = {e}.entity_id
                      AND d.campaign_id = {campaign_id}
                      AND d.revoked_at IS NULL
                )
            ))
        ), FALSE)"""


def hidden_sql(
    *,
    edit_ok: str,
    cs_code: str,
    ls_code: str,
    mode: str,
    inc_noncanon: str,
    inc_archived: str,
    reference_visible: str,
) -> str:
    """Whether a lifecycle-managed row is hidden in `mode` (`reference` or `browse`), given its `edit_ok`."""
    return f"""(
        {ls_code} = 'deleted'
        OR (
            {mode} = 'reference'
            AND NOT {edit_ok}
            AND NOT ({cs_code} = ANY({reference_visible}))
        )
        OR (
            {mode} = 'browse'
            AND NOT (
                ({cs_code} = 'canon' OR ({edit_ok} AND {inc_noncanon}))
                AND ({ls_code} = 'active' OR ({edit_ok} AND {inc_archived}))
            )
        )
    )"""


_RENAMED: Final = ("campaign_id", "user_id", "world_id")


def campaign_can_edit_sql(source: str) -> str:
    """The viewer's campaign capability (`:pcg_capability`, withheld by `:pcg_reader_only`), from the authority statement
    row `source` (a relation name or a parenthesized authority statement with an alias)."""
    return (
        f"(SELECT (role_codes @> jsonb_build_array(CAST(:pcg_capability AS text)))"
        f" AND NOT CAST(:pcg_reader_only AS boolean) FROM {source})"
    )


def read_private_sql(source: str) -> str:
    """The viewer's world `world.canon.read_private`, from the authority statement row `source` (the role sets above)."""
    return (
        "(SELECT world_status IS NOT NULL AND ("
        " EXISTS (SELECT 1 FROM jsonb_array_elements_text(world_role_codes) r"
        "         WHERE r = ANY(CAST(:pcg_rp_roles AS text[])))"
        " OR (COALESCE(world_use_grant, FALSE) AND CAST(:pcg_rp_use AS boolean))"
        " OR (CAST(:pcg_rp_admin AS boolean) AND EXISTS ("
        "     SELECT 1 FROM jsonb_array_elements_text(system_role_codes) s"
        f"     WHERE s = ANY(CAST(:pcg_admin_roles AS text[]))))) FROM {source})"
    )


def viewer_params(*, capability: str, reader_only: bool = False) -> dict[str, Any]:
    """The binds of `campaign_can_edit_sql` and `read_private_sql`."""
    return {
        "pcg_capability": capability,
        "pcg_reader_only": reader_only,
        "pcg_rp_roles": list(READ_PRIVATE_WORLD_ROLES),
        "pcg_rp_use": READ_PRIVATE_BY_USE_GRANT,
        "pcg_rp_admin": READ_PRIVATE_BY_ADMINISTRATION,
        "pcg_admin_roles": list(ADMINISTERING_SYSTEM_ROLES),
    }


def reference_hidden_sql(*, source: str, cs_code: str, ls_code: str) -> str:
    """Whether a world definition that is not governed per character (a location, an organization, ...) is hidden from
    the viewer in reference mode: the `lifecycle_hidden_entity_ids` rule (campaign capability **and** world private read
    show unpublished definitions), its viewer read from the authority statement row `source`."""
    viewer = f"({campaign_can_edit_sql(source)} AND {read_private_sql(source)})"
    return hidden_sql(
        edit_ok=viewer,
        cs_code=cs_code,
        ls_code=ls_code,
        mode="'reference'",
        inc_noncanon="FALSE",
        inc_archived="FALSE",
        reference_visible="CAST(:pcg_reference_visible AS text[])",
    )


@dataclass(frozen=True)
class PcGate:
    """The in-statement player-character visibility of one caller through one campaign (module docstring). Embed
    `hidden(e=..., et=...)` in a disclosing statement and bind `params`."""

    authority_sql: str
    params: dict[str, Any]

    def _source(self) -> str:
        return f"({self.authority_sql}) pcg_auth"

    def hidden(self, *, e: str, et: str) -> str:
        cs_code = (
            f"(SELECT pcg_cs.code FROM core.canon_statuses pcg_cs "
            f"WHERE pcg_cs.canon_status_id = {e}.canon_status_id)"
        )
        ls_code = (
            f"(SELECT pcg_ls.code FROM core.lifecycle_statuses pcg_ls "
            f"WHERE pcg_ls.lifecycle_status_id = {e}.lifecycle_status_id)"
        )
        origin = (
            f"(SELECT pcg_o.origin_campaign_id FROM character.character_authoring_origins pcg_o "
            f"WHERE pcg_o.character_id = {e}.entity_id)"
        )
        campaign_can_edit = campaign_can_edit_sql(self._source())
        read_private = read_private_sql(self._source())
        edit_ok = character_ok_sql(
            e=e,
            cs_code=cs_code,
            origin=origin,
            campaign_can_edit=campaign_can_edit,
            can_edit=f"({campaign_can_edit} AND {read_private})",
            campaign_id="CAST(:pcg_campaign_id AS uuid)",
            never_published="CAST(:pcg_never_published AS text[])",
        )
        return f"""({et}.code = 'player_character' AND {
            hidden_sql(
                edit_ok=edit_ok,
                cs_code=cs_code,
                ls_code=ls_code,
                mode="CAST(:pcg_mode AS text)",
                inc_noncanon="CAST(:pcg_inc_noncanon AS boolean)",
                inc_archived="CAST(:pcg_inc_archived AS boolean)",
                reference_visible="CAST(:pcg_reference_visible AS text[])",
            )
        })"""


def build_pc_gate(
    *,
    user_id: uuid.UUID,
    campaign_id: uuid.UUID,
    world_id: uuid.UUID,
    capability: str,
    mode: Literal["reference", "browse"],
    include_noncanon: bool = False,
    include_archived: bool = False,
    reader_only: bool = False,
) -> PcGate:
    """The gate of `user_id` through `campaign_id` on `world_id`. `capability` is the campaign capability the consumer
    lets show unpublished definitions (`canon.edit`); `reader_only` withholds it, as the consumer's own flag does."""
    # correction F-3, D-5: expiry is judged at the disclosing statement's own start, one instant for every embedded
    # copy of the authority statement in it (never the transaction's start)
    statement = build_authority_statement(
        user_id=user_id, campaign_id=campaign_id, world_id=world_id, as_of=STATEMENT_INSTANT
    )
    sql = statement.sql
    for name in _RENAMED:
        sql = re.sub(rf"(?<!:):{name}\b", f":pcg_{name}", sql)
    params: dict[str, Any] = {f"pcg_{k}": v for k, v in statement.parameters.items()}
    params.update(viewer_params(capability=capability, reader_only=reader_only))
    params.update(
        {
            "pcg_never_published": sorted(NEVER_PUBLISHED_STATUSES),
            "pcg_mode": mode,
            "pcg_inc_noncanon": include_noncanon,
            "pcg_inc_archived": include_archived,
            "pcg_reference_visible": list(REFERENCE_VISIBLE_CANON_STATUSES),
        }
    )
    return PcGate(authority_sql=sql, params=params)


_NOBODY = uuid.UUID(int=0)

#: The gate's SQL text is the same for every caller (only its binds differ), so fragments embed one template and bind
#: `pcg_on` false when they have no gate (no campaign: no unpublished player character shows anyway).
_TEMPLATE: Final = build_pc_gate(
    user_id=_NOBODY,
    campaign_id=_NOBODY,
    world_id=_NOBODY,
    capability="canon.edit",
    mode="reference",
)


def pc_gate_sql(*, e: str, et: str) -> str:
    """TRUE when row `e` (type row `et`) is a player character the bound gate hides; FALSE when no gate is bound."""
    return f"(CAST(:pcg_on AS boolean) AND {_TEMPLATE.hidden(e=e, et=et)})"


def pc_gate_params(gate: PcGate | None) -> dict[str, Any]:
    """The binds of `pc_gate_sql` for `gate`, or switched off."""
    if gate is None:
        return {**_TEMPLATE.params, "pcg_on": False}
    if gate.authority_sql != _TEMPLATE.authority_sql:
        raise ValueError("a gate's authority statement differs from the embedded template")
    return {**gate.params, "pcg_on": True}


def gated_entity_names(
    connection: Any, entity_ids: list[uuid.UUID], *, gate: PcGate
) -> dict[uuid.UUID, str]:
    """The canonical names of `entity_ids` that the gate does not hide, read by the statement that judges them: a
    projection that names a player character takes the name from here."""
    from sqlalchemy import text

    if not entity_ids:
        return {}
    rows = connection.execute(
        text(f"""
            SELECT e.entity_id, e.canonical_name
            FROM core.entities e
            JOIN core.entity_types et ON et.entity_type_id = e.entity_type_id
            WHERE e.entity_id = ANY(CAST(:pcg_ids AS uuid[]))
              AND NOT {pc_gate_sql(e="e", et="et")}
        """),
        {**pc_gate_params(gate), "pcg_ids": list(entity_ids)},
    ).all()
    return {row.entity_id: str(row.canonical_name) for row in rows}
