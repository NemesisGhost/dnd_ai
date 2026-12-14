"""Operator procedures must work as written (P15-C22-S03)."""

import re
from pathlib import Path

import pytest

from dnd_ai.commands import local_auth

REPO_ROOT = Path(__file__).resolve().parents[2]

# Current procedures that tell an operator to run scripts/bootstrap_admin.py.
BOOTSTRAP_PROCEDURES = (
    "docs/operations/start-locally.md",
    "docs/operations/reset-development-database.md",
    "docs/delivery/companion-scenarios.md",
    "scripts/bootstrap_admin.py",
)


@pytest.mark.parametrize("relative_path", BOOTSTRAP_PROCEDURES)
def test_documented_bootstrap_login_name_is_accepted(relative_path: str) -> None:
    content = (REPO_ROOT / relative_path).read_text(encoding="utf-8")
    # A usage line may continue with a backslash, so join continuations first.
    joined = re.sub(r"\\+\s*\n\s*", " ", content)
    names = re.findall(r"bootstrap_admin\.py\b[^\n`]*?--login-name[ =]+([A-Za-z0-9._-]+)", joined)

    assert names, f"{relative_path} shows no bootstrap command with a login name"
    for name in names:
        # Raises LoginNameFormatError for a reserved or malformed name, as the script would.
        local_auth._validate_login_name_format(local_auth.normalize_login_name(name))
