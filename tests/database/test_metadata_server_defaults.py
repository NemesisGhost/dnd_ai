"""SQLAlchemy metadata server_default drift detection.

Split from test_phase4_remaining_issues.py (DEVELOPMENT.md §2.1).
`alembic check` does not compare server defaults (compare_server_default is
off in env.py — see tables/_shared.py's _provenance_columns() docstring),
so a metadata default that PostgreSQL would reject outright (like a bare
subquery) is otherwise invisible to CI. This walks every column in the
metadata with a text() server_default and asserts it matches what
PostgreSQL actually stores for that column, reading the live defaults once and
reporting every mismatch together.
"""

import pytest
from sqlalchemy import Connection, text

from dnd_ai.persistence.tables import metadata

pytestmark = pytest.mark.database


def _text_server_defaults() -> list[tuple[str, str, str, str]]:
    """(schema, table, column, declared default text) for every column in the
    metadata whose server_default is a text() clause. Skips columns whose
    server-side default is something else entirely (e.g. Identity()), which
    have no comparable literal text and are not this bug's shape."""
    out = []
    for table in metadata.tables.values():
        assert table.schema is not None, f"table {table.name} has no schema"
        for column in table.columns:
            default = column.server_default
            if default is None or not hasattr(default, "arg"):
                continue
            arg = default.arg
            if hasattr(arg, "text"):
                out.append((table.schema, table.name, column.name, arg.text))
    return out


def _live_column_defaults(
    connection: Connection, schemas: set[str]
) -> dict[tuple[str, str, str], str | None]:
    """(schema, table, column) -> `information_schema.columns.column_default` for every column of the schemas,
    fetched once. A column that is absent from the result is absent from the live schema; a column present
    with `None` has no default there. The two are different findings."""
    rows = connection.execute(
        text(
            "SELECT table_schema, table_name, column_name, column_default "
            "FROM information_schema.columns WHERE table_schema = ANY(:schemas)"
        ),
        {"schemas": sorted(schemas)},
    )
    return {(r[0], r[1], r[2]): r[3] for r in rows}


def default_mismatches(
    declared: list[tuple[str, str, str, str]], live: dict[tuple[str, str, str], str | None]
) -> list[str]:
    """One line per declared default the live schema does not match, in (schema, table, column) order. The
    comparison is the original's: the declared text against the stored `column_default`, exactly, with no
    normalization."""
    found = []
    for schema, table, column, default in sorted(declared):
        if (schema, table, column) not in live:
            found.append(
                f"{schema}.{table}.{column}: the column is missing from the live schema "
                f"(tables.py declares default {default!r})"
            )
            continue
        actual = live[(schema, table, column)]
        if actual != default:
            found.append(
                f"{schema}.{table}.{column}: tables.py declares default {default!r}, "
                f"but the live schema has {actual!r}" + (" (no default)" if actual is None else "")
            )
    return found


def test_every_metadata_server_default_matches_the_live_schema(db_connection: Connection) -> None:
    declared = _text_server_defaults()
    assert declared, "the metadata declares no text() server defaults, so nothing was compared"
    live = _live_column_defaults(db_connection, {schema for schema, _t, _c, _d in declared})
    mismatches = default_mismatches(declared, live)
    assert not mismatches, (
        f"{len(mismatches)} of {len(declared)} server defaults differ from the live schema — "
        "PostgreSQL may have silently rejected the declared form (e.g. a bare subquery is not "
        "a valid column DEFAULT):\n" + "\n".join(f"  - {m}" for m in mismatches)
    )
