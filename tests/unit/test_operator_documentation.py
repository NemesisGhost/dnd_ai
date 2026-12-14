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


# Documents that give a host-side database address.
HOST_URL_DOCUMENTS = (
    ".env.example",
    "docs/DEVELOPMENT.md",
    "docs/operations/start-locally.md",
)


@pytest.mark.parametrize("relative_path", HOST_URL_DOCUMENTS)
def test_host_database_address_is_the_published_ipv4_loopback(relative_path: str) -> None:
    """compose.override.yaml publishes `db` on 127.0.0.1 only. On Windows `localhost` tries ::1
    first and can wait about two minutes before falling back (F-C22-045)."""
    content = (REPO_ROOT / relative_path).read_text(encoding="utf-8")

    assert re.findall(r"postgresql\S*@localhost\b", content) == []
    assert re.findall(r"(?:host-side tools at|addressing|It addresses) `localhost`", content) == []


def test_recovery_environment_files_define_every_variable_compose_requires() -> None:
    """Compose interpolates every service before running any command, so a disposable environment
    file that omits one required variable cannot even start `db` (F-C22-046)."""
    compose = (REPO_ROOT / "compose.yaml").read_text(encoding="utf-8")
    required = set(re.findall(r"\$\{([A-Z0-9_]+):\?", compose))
    recovery = (REPO_ROOT / "docs/operations/DATABASE_RECOVERY.md").read_text(encoding="utf-8")
    blocks = re.findall(r"<<'EOF'\n(.*?)\nEOF", recovery, re.DOTALL)
    blocks += re.findall(r'\$envContent = @"\n(.*?)\n"@', recovery, re.DOTALL)

    assert required
    assert len(blocks) == 4, "a Bash and a PowerShell block for each of the two files shown"
    for block in blocks:
        defined = set(re.findall(r"^([A-Z0-9_]+)=", block, re.MULTILINE))
        assert required - defined == set(), block.splitlines()[0]
