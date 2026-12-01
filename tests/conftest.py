"""Pytest configuration and shared fixtures.

Per docs/PLAN.md §24.0 and ADR 0012: tests/database and tests/scenario run
against a PostgreSQL 18 server — a local or self-hosted install for
development, a disposable containerized instance in CI
(.github/workflows/ci.yml) — the same major version throughout
(docs/DATABASE_CONVENTIONS.md §2.1). This fixture does not distinguish
between the two, because there is nothing target-specific left to
distinguish. Whatever DATABASE_URL points at is treated as an
admin/bootstrap connection with CREATEDB. Each test session creates its own
throwaway database on it (dnd_ai_test_<random>), migrates it to head, and
drops it afterward. AWS RDS remains usable as an optional, no-longer-verified
target for anyone who chooses it (docs/adr/0012-self-hosted-docker-deployment-and-ci-verification.md);
scripts/aws-db-allow-my-ip.sh is the reachability mechanism for that path.

If a caller has already created and migrated a database for this run, set
DND_AI_TEST_DATABASE_URL to it and this fixture connects directly instead of
provisioning its own.

tests/database and tests/scenario are required verification, not optional
coverage (docs/PLAN.md §23.0) — missing configuration and an unsupported
PostgreSQL major version both FAIL the session (DatabaseConfigurationError /
UnsupportedPostgresVersionError below), never pytest.skip(). A skip here
previously let every PostgreSQL-backed test report "skipped" while pytest
still exited 0 — a false-green that verified nothing.

tests/unit must not depend on any fixture here — it runs with no database.
Markers (unit, database, scenario) are registered in pyproject.toml, not here.
"""

import contextlib
import os
import shutil
import subprocess
import sys
import time
import uuid
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path
from typing import IO

import psycopg
import pytest
from dotenv import load_dotenv
from sqlalchemy import URL, Connection, Engine, create_engine, make_url, text
from sqlalchemy.exc import DBAPIError

# Registered by name as this conftest's `pytest_runtest_teardown` hook (trylast: after the test's fixture finalizers).
from tests.fastapi_cache_support import check_at_session_start as _check_fastapi_caches
from tests.fastapi_cache_support import (
    pytest_runtest_teardown as pytest_runtest_teardown,  # noqa: F401, PLC0414
)

REPO_ROOT = Path(__file__).resolve().parent.parent
ALEMBIC_INI = REPO_ROOT / "database" / "alembic.ini"

# --- Per-run pytest basetemp -------------------------------------------
#
# A *fixed* basetemp name (this project previously used a bare
# .pytest_tmp/, then .tmp/pytest-tmp/) can end up owned by an ACL a later
# session — a different Windows sandbox identity, observed twice on this
# project — can neither read, write, nor take ownership of. Once that
# happens the name itself is permanently poisoned: every session that
# reuses it fails every tmp_path-dependent test at fixture teardown,
# regardless of that test's own logic, and picking yet another fixed name
# only postpones the same failure to whenever *that* name's creating
# identity next differs from a later one.
#
# The fix is structural, not another fixed name: every pytest process
# generates its own fresh, uniquely named basetemp under this workspace's
# gitignored .tmp/ scratch directory before pytest's built-in tmpdir
# plugin ever reads config.option.basetemp — so each run is created by,
# and only ever used by, the identity running it. A stale directory left
# by a previous run (crashed before cleanup, or simply inaccessible to
# this identity) is never selected again; at most it sits unused under
# .tmp/ until an identity that *can* remove it does so opportunistically.
_PYTEST_TMP_ROOT = REPO_ROOT / ".tmp"
_PYTEST_RUN_DIR_PREFIX = "pytest-tmp-"


# A run proves it is alive by holding an exclusive OS lock on `<run dir>.lock` for the life of its
# process. The operating system releases the lock when the process ends, however it ends, so a
# crashed run is recognised as stale and a live one (another shard, another terminal, a tool
# running a focused test) is never mistaken for one. Without this, every session's startup sweep
# deleted every other session's basetemp, and a second pytest process started while a first was
# running removed the first's temporary files under it.
_RUN_LOCK_SUFFIX = ".lock"
_held_run_locks: dict[Path, IO[bytes]] = {}


def _run_lock_path(run_dir: Path) -> Path:
    return run_dir.with_name(run_dir.name + _RUN_LOCK_SUFFIX)


def _try_exclusive_lock(handle: IO[bytes]) -> bool:
    """Take a non-blocking exclusive lock on the first byte of `handle`; False if another handle
    (in this or any other process) holds it. Works the same on Windows and POSIX."""
    try:
        handle.seek(0)
        if sys.platform == "win32":
            import msvcrt

            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)  # type: ignore[attr-defined]
        else:
            import fcntl

            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


# Registering a run (creating its lock file and locking it) and sweeping stale runs both happen
# under one short-lived mutex file, `.tmp/sweep.mutex`. Without it there is an interval between a
# new run creating its lock file and locking it in which a sweeping process finds an unlocked lock
# file, concludes its run is dead and deletes it (on POSIX; on Windows the sweep's own probe can
# instead make the registrant's lock attempt fail). With it the two are strictly ordered: either the
# registration finishes first, so the sweep sees a held lock, or it starts after the sweep ended.
_SWEEP_MUTEX_NAME = "sweep.mutex"
_MUTEX_WAIT_SECONDS = 60.0

# A test seam: called between creating a run's lock file and locking it, the exact interval above.
_registration_pause: Callable[[], None] | None = None


@contextlib.contextmanager
def _sweep_mutex() -> Iterator[None]:
    """Hold the sweep/registration mutex for the duration of the block."""
    _PYTEST_TMP_ROOT.mkdir(parents=True, exist_ok=True)
    handle = (_PYTEST_TMP_ROOT / _SWEEP_MUTEX_NAME).open("a+b")
    handle.write(b"x")
    handle.flush()
    deadline = time.monotonic() + _MUTEX_WAIT_SECONDS
    try:
        while not _try_exclusive_lock(handle):
            if time.monotonic() > deadline:
                raise TimeoutError(f"could not take {_SWEEP_MUTEX_NAME} within the wait")
            time.sleep(0.02)
        yield
    finally:
        handle.close()  # closing releases the lock


def _hold_run_lock(run_dir: Path) -> None:
    """Create and keep locked this run's lock file (until the process exits)."""
    with _sweep_mutex():
        handle = _run_lock_path(run_dir).open("a+b")
        handle.write(b"x")
        handle.flush()
        if _registration_pause is not None:
            _registration_pause()
        if not _try_exclusive_lock(handle):  # a fresh uuid name, under the mutex: cannot happen
            handle.close()
            raise RuntimeError(f"could not lock {_run_lock_path(run_dir)}")
        _held_run_locks[run_dir] = handle


def _release_run_lock(run_dir: Path) -> None:
    """Drop this process's hold on `run_dir`'s lock (tests use it to simulate a run ending)."""
    handle = _held_run_locks.pop(run_dir, None)
    if handle is not None:
        handle.close()


def _new_pytest_run_basetemp() -> Path:
    """A fresh, unique path under _PYTEST_TMP_ROOT, with its liveness lock held. The directory
    itself is not created here — pytest's own TempPathFactory.getbasetemp()
    creates it (0o700) the first time a test actually asks for
    tmp_path/tmp_path_factory, which also means a session that never
    touches either never creates a directory here at all. _PYTEST_TMP_ROOT
    (.tmp/) itself is created eagerly, though: getbasetemp()'s own mkdir
    call is not parents=True, so it requires .tmp/ to already exist — true
    on an established checkout, but not guaranteed on a fresh one."""
    _PYTEST_TMP_ROOT.mkdir(parents=True, exist_ok=True)
    run_dir = _PYTEST_TMP_ROOT / f"{_PYTEST_RUN_DIR_PREFIX}{uuid.uuid4().hex}"
    _hold_run_lock(run_dir)
    return run_dir


def _cleanup_stale_pytest_run_dirs(keep: Path) -> None:
    """Best-effort removal of *finished* runs' basetemp directories, skipping `keep` (this run's
    own, not created yet at this point), any run whose liveness lock is still held, and anything
    this identity can't remove — an inaccessible leftover from a different identity is exactly
    the case this whole mechanism exists to make irrelevant, not something worth failing a test
    session over. A directory with no lock file (left by an older version of this hook) counts
    as finished. Never raises."""
    if not _PYTEST_TMP_ROOT.is_dir():
        return
    try:
        with _sweep_mutex():
            _sweep_stale_run_dirs(keep)
    except OSError:
        return
    except TimeoutError:
        return


def _sweep_stale_run_dirs(keep: Path) -> None:
    names = {
        candidate.name.removesuffix(_RUN_LOCK_SUFFIX)
        for candidate in _PYTEST_TMP_ROOT.glob(f"{_PYTEST_RUN_DIR_PREFIX}*")
    }
    for name in sorted(names):
        candidate = _PYTEST_TMP_ROOT / name
        if candidate == keep:
            continue
        lock_path = _run_lock_path(candidate)
        probe: IO[bytes] | None = None
        try:
            if lock_path.exists():
                probe = lock_path.open("r+b")
                if not _try_exclusive_lock(probe):
                    probe.close()
                    continue  # its process is still running: not ours to remove
            if candidate.exists():
                shutil.rmtree(candidate)
            if probe is not None:
                probe.close()
                probe = None
                lock_path.unlink(missing_ok=True)
        except OSError:
            continue
        finally:
            if probe is not None:
                probe.close()


@pytest.hookimpl(tryfirst=True)
def pytest_configure(config: pytest.Config) -> None:
    """Assigns this run's own unique basetemp unless the caller already
    supplied --basetemp explicitly (left untouched either way). Runs via
    pytest's own public pytest_configure hook — the same extension point
    any plugin uses, not a private internal — and must run before the
    built-in tmpdir plugin's own pytest_configure() captures
    config.option.basetemp into its TempPathFactory; `tryfirst=True`
    makes that ordering explicit rather than relying on conftest.py
    hooks incidentally running first. tests/unit/test_pytest_tmp_setup.py
    proves this ordering behaviorally, via a real subprocess.
    """
    if config.option.basetemp is not None:
        return
    run_dir = _new_pytest_run_basetemp()
    config.option.basetemp = str(run_dir)
    _cleanup_stale_pytest_run_dirs(keep=run_dir)


# --- CI test sharding ----------------------------------------------------
#
# The full suite outgrew CI's 30-minute job budget in a single process
# (PR #66: ~26 minutes of pytest alone), so .github/workflows/ci.yml runs it
# as parallel shards, each against its own disposable PostgreSQL 18 service
# container. CI_TEST_SHARD="<index>/<total>" (1-based) keeps only this
# shard's test files; unset, every collected test runs, as it always has
# locally. Whole files are assigned, never individual tests, so a module's
# fixtures and its tests' order within the shared session database are
# unchanged. Files are dealt round-robin in sorted order: every shard
# collects the same checkout, so the partition is deterministic, disjoint,
# and covers every file — and the slow, alphabetically adjacent test_api_*
# modules spread evenly across shards instead of landing on one.
_TEST_SHARD_ENV_VAR = "CI_TEST_SHARD"


def _parse_test_shard(value: str) -> tuple[int, int]:
    """'2/4' -> (2, 4). Anything else is a usage error, never a silent
    fallback to running everything (or nothing)."""
    index_text, separator, total_text = value.strip().partition("/")
    try:
        index, total = int(index_text), int(total_text)
    except ValueError:
        index = total = 0
    if not separator or total < 1 or not 1 <= index <= total:
        raise pytest.UsageError(
            f"{_TEST_SHARD_ENV_VAR} must be '<index>/<total>' with 1 <= index <= total, "
            f"got {value!r}"
        )
    return index, total


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup(item: pytest.Item) -> None:
    """Before any fixture of a test that uses the HTTP race harness, collect the garbage earlier tests left
    (`tests.http_race_support.settle_before_race_test`; the P15-C11 E4 harness correction). The harness is consulted
    only if a collected module has already imported it."""
    harness = sys.modules.get("tests.http_race_support")
    if harness is not None:
        harness.settle_before_race_test(item)


def pytest_sessionstart(session: pytest.Session) -> None:
    """The deadline report's process-level hooks are installed here, the one supported installation point: before
    collection imports any test module and before any test runs a worker, so no thread can be iterating the class-level
    listener collections being extended (`tests.deadline_diagnostics.install`; idempotent, never undone). Then this
    session's recording session begins: what those hooks record from now on is this session's
    (`tests.deadline_diagnostics.begin_session`; an in-process `pytest.main()` nests its own inside)."""
    from tests import deadline_diagnostics

    _check_fastapi_caches()
    deadline_diagnostics.install()
    deadline_diagnostics.begin_session(session.config)


def pytest_unconfigure(config: pytest.Config) -> None:
    """When the session ends, passed, failed or interrupted, only its own recording session ends
    (`tests.http_race_support.end_session`): no listener is removed, so an enclosing session and a worker still
    dispatching are unaffected."""
    harness = sys.modules.get("tests.http_race_support")
    if harness is not None:
        harness.end_session(config)
        return
    diagnostics = sys.modules.get("tests.deadline_diagnostics")
    if diagnostics is not None:
        diagnostics.end_session(config)


def _shard_files(files: Sequence[str], index: int, total: int) -> set[str]:
    """The test files shard `index` of `total` runs (round-robin over the
    sorted, de-duplicated file list)."""
    ordered = sorted(set(files))
    return {path for position, path in enumerate(ordered) if position % total == index - 1}


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    raw_shard = os.environ.get(_TEST_SHARD_ENV_VAR)
    if not raw_shard:
        return
    index, total = _parse_test_shard(raw_shard)
    keep = _shard_files([item.nodeid.split("::", 1)[0] for item in items], index, total)
    selected = [item for item in items if item.nodeid.split("::", 1)[0] in keep]
    deselected = [item for item in items if item.nodeid.split("::", 1)[0] not in keep]
    if deselected:
        config.hook.pytest_deselected(items=deselected)
    items[:] = selected


# docs/DATABASE_CONVENTIONS.md §2.1 pins one PostgreSQL major version across
# local, dev/staging/prod, and CI.
REQUIRED_POSTGRES_MAJOR_VERSION = 18

# PR #21's CI run 31312847929 hit a 'psycopg.OperationalError: SSL error:
# unexpected eof while reading' on a completely unrelated, simple lookup
# (tests/database/test_phase7_reparent_guards.py::
# test_a_story_arcs_status_can_still_be_updated) roughly 40 minutes into a
# single pytest session, after 2,278 other tests had already passed
# cleanly — no failed assertion, no schema, migration, or constraint
# error. The evidence confirms the connection was interrupted; it does
# NOT distinguish which of two mechanisms caused that interruption: (a)
# the connection went stale while idle in the pool between checkouts and
# was then handed back out, or (b) it was actively executing that lookup
# when something (AWS RDS or a network path in front of it) dropped it
# mid-statement. Both are consistent with the observed symptom. This
# comment does not claim to know which one actually happened.
#
# pool_pre_ping=True (applied to both test engines below) makes
# SQLAlchemy issue a lightweight liveness check on every checkout,
# transparently discarding and replacing a connection that fails it —
# mitigating mechanism (a) specifically, a well-documented and common
# failure mode for long-lived pooled connections against RDS. It does
# nothing for, and cannot prevent or replay, mechanism (b): a connection
# that dies *mid-statement* while a test is actively using it has no safe
# way to be resumed, so that failure mode, if it recurs, still surfaces
# as a real test error rather than being silently retried or concealed.
# Whether this setting actually prevents a recurrence of PR #21's failure
# is unknown until a fresh CI run on the corrected head passes — this is
# a narrow, well-justified resilience improvement for a plausible
# mechanism, not a confirmed fix for a proven root cause.
#
# pool_recycle proactively retires any pooled connection older than this
# many seconds rather than waiting for pre-ping to catch it reactively —
# cheap insurance given RDS-side or network idle timeouts can be shorter
# than a full CI run, and equally scoped to mechanism (a) above.
_TEST_ENGINE_POOL_PRE_PING = True
_TEST_ENGINE_POOL_RECYCLE_SECONDS = 1800

# An unreachable PostgreSQL host (a silently-blackholed address, a listener
# that never completes the startup handshake, ...) or a stuck `alembic
# upgrade head` used to hang postgres_engine() indefinitely — no timeout on
# any connection attempt or on the migration subprocess meant a bad target
# silently consumed the entire pytest run (and CI job) instead of failing
# fast with a diagnosis. Every create_engine() call below now passes
# connect_args=_connect_args() (a bounded libpq connect_timeout, which
# covers the full connection handshake, not just the initial TCP SYN/ACK),
# and _run_alembic_upgrade()/_run_bounded_subprocess() pass a bounded
# subprocess timeout. Both are read as module attributes at call time
# (never captured as default-argument values), so tests can monkeypatch
# them to small values without waiting out the real production bound.
_DB_CONNECT_TIMEOUT_SECONDS = 10
_MIGRATION_SUBPROCESS_TIMEOUT_SECONDS = 300

load_dotenv()


class DatabaseConfigurationError(RuntimeError):
    """Neither DATABASE_URL nor DND_AI_TEST_DATABASE_URL is set.

    Raised rather than pytest.skip()ped: tests/database and tests/scenario
    are required verification, and a skip here used to let every
    PostgreSQL-backed test report "skipped" while pytest still exited 0 — a
    false-green that never actually verified anything.
    """


class UnsupportedPostgresVersionError(RuntimeError):
    """The connected server's major version isn't REQUIRED_POSTGRES_MAJOR_VERSION.

    docs/DATABASE_CONVENTIONS.md §2.1 pins one PostgreSQL major version
    across local, dev/staging/prod, and CI. A mismatch here means the
    developer's (or CI's) target has drifted from that pin — exactly the
    class of problem ADR 0011's two-tier verification model exists to
    catch — so it must fail the run rather than quietly test against the
    wrong version.
    """


class DatabaseSetupError(RuntimeError):
    """Base class for every diagnosed test-database-setup failure below.
    Never raised directly — always one of the two subclasses, chosen by
    _classify_setup_failure() rather than assumed. Catch this to handle
    "database setup failed, for a reason with an actionable, redacted
    diagnosis" generically; catch a specific subclass to distinguish a
    hang from an immediate rejection."""


class DatabaseSetupTimeoutError(DatabaseSetupError):
    """A PostgreSQL connection attempt, or the Alembic migration
    subprocess, did not complete within its bounded timeout while
    provisioning the ephemeral test database.

    Raised instead of letting the underlying psycopg connection or the
    `alembic upgrade head` subprocess hang indefinitely — see
    _DB_CONNECT_TIMEOUT_SECONDS/_MIGRATION_SUBPROCESS_TIMEOUT_SECONDS
    above. Reserved for a *genuine* timeout: psycopg's own
    ConnectionTimeout (raised precisely when connect_timeout expires) or
    subprocess.TimeoutExpired — never a catch-all for "some DBAPIError
    happened," which is what DatabaseConnectionError below is for.
    """


class DatabaseConnectionError(DatabaseSetupError):
    """A PostgreSQL connection attempt, or a statement run while
    provisioning the ephemeral test database, failed immediately — for a
    reason *other* than a bounded timeout expiring. _classify_setup_failure()
    labels the specific category where recognizable: authentication, DNS
    resolution, connection refused/closed, TLS/SSL, a missing database, or
    insufficient privilege are the ones this project has actually observed
    (real regression tests exist for each — see
    tests/database/test_conftest_setup_diagnostics.py and
    tests/unit/test_conftest_database_setup_timeouts.py); an unrecognized
    case still gets a generic label, never a timeout claim it doesn't
    deserve. Always built via _build_connection_error(), which redacts the
    target URL and strips any password out of the underlying driver error
    text too, so this can be printed safely to test output or CI logs.
    """


def _missing_database_configuration_error() -> DatabaseConfigurationError:
    """Factored out of postgres_engine() so the missing-configuration path
    can be unit-tested (tests/unit/test_conftest_guards.py) without a live
    PostgreSQL server or invoking the real fixture."""
    return DatabaseConfigurationError(
        "Neither DATABASE_URL nor DND_AI_TEST_DATABASE_URL is set. "
        "tests/database and tests/scenario require a real PostgreSQL server "
        "and cannot be skipped — point DATABASE_URL at a local/self-hosted "
        f"PostgreSQL {REQUIRED_POSTGRES_MAJOR_VERSION} server per docs/DEVELOPMENT.md §3 "
        "(compose.yaml provides one), or an optional AWS dev endpoint per "
        "docs/DEVELOPMENT.md §3.5."
    )


def _check_server_major_version(version_num: int) -> None:
    """Pure version-number check, split from _require_supported_postgres()
    below so it can be unit-tested (tests/unit/test_conftest_guards.py)
    without a live PostgreSQL server.

    version_num is PostgreSQL's own server_version_num encoding — e.g.
    180004 for 18.4. For PostgreSQL 10+ (every version this project
    supports), the major version is the value floor-divided by 10000.
    """
    major = version_num // 10000
    if major != REQUIRED_POSTGRES_MAJOR_VERSION:
        raise UnsupportedPostgresVersionError(
            f"Connected PostgreSQL server is major version {major} "
            f"(server_version_num={version_num}); this project requires "
            f"PostgreSQL {REQUIRED_POSTGRES_MAJOR_VERSION}.x — see "
            "docs/DATABASE_CONVENTIONS.md §2.1."
        )


def _require_supported_postgres(engine: Engine) -> None:
    """Connects and enforces REQUIRED_POSTGRES_MAJOR_VERSION before the
    caller does anything else with `engine` — in particular, before
    postgres_engine() provisions the ephemeral test database, so a version
    mismatch fails immediately rather than after creating state that then
    has to be cleaned up. Applied identically on both the DATABASE_URL and
    DND_AI_TEST_DATABASE_URL paths, so local and CI can't diverge here.
    """
    try:
        with engine.connect() as conn:
            version_num = int(conn.execute(text("SHOW server_version_num")).scalar_one())
    except DBAPIError as exc:
        raise _build_connection_error("Connecting to PostgreSQL", engine.url, exc) from exc
    _check_server_major_version(version_num)


def _connect_args() -> dict[str, object]:
    """The bounded libpq connect_timeout applied to every psycopg
    connection made while provisioning/tearing down the ephemeral test
    database — factored out (like _test_engine_kwargs() below) so it's
    unit-testable as plain data and so tests/unit/
    test_conftest_database_setup_timeouts.py can monkeypatch
    _DB_CONNECT_TIMEOUT_SECONDS down for a fast regression test rather
    than waiting out the real production bound."""
    return {"connect_timeout": _DB_CONNECT_TIMEOUT_SECONDS}


def _test_engine_kwargs() -> dict[str, object]:
    """The pool-resilience/connection-timeout kwargs applied to both
    create_engine() calls in postgres_engine() below — factored out to a
    pure function, rather than inlined at each call site, so the settings
    are unit-testable (tests/unit/test_conftest_guards.py) as plain data
    without asserting on SQLAlchemy's own (partly private) Pool/Engine
    internals."""
    return {
        "pool_pre_ping": _TEST_ENGINE_POOL_PRE_PING,
        "pool_recycle": _TEST_ENGINE_POOL_RECYCLE_SECONDS,
        "connect_args": _connect_args(),
    }


def _redact_database_url(url: str | URL) -> str:
    """Renders `url` with any password masked. Tolerates a URL that fails
    to parse (e.g. malformed input) rather than raising — a diagnostic-
    message helper must never itself blow up and replace the real error
    it was building a message for."""
    try:
        parsed = url if isinstance(url, URL) else make_url(url)
    except Exception:
        return "<database URL (unparseable)>"
    return parsed.render_as_string(hide_password=True)


def _redact_secret(text_: str, url: str | URL) -> str:
    """Strips `url`'s literal password (if any) out of arbitrary text —
    e.g. a driver or subprocess exception's own message — as defense in
    depth beyond the redacted URL _setup_timeout_error() already builds,
    which never includes it in the first place."""
    try:
        parsed = url if isinstance(url, URL) else make_url(url)
    except Exception:
        return text_
    password = parsed.password
    if password:
        return text_.replace(password, "***")
    return text_


def _classify_setup_failure(cause: BaseException) -> tuple[type[DatabaseSetupError], str]:
    """Inspects `cause` (a caught DBAPIError from a database-setup
    connection or statement) and returns which DatabaseSetupError
    subclass it represents, plus a short human-readable label for the
    message.

    Only psycopg's own ConnectionTimeout — raised precisely when
    connect_timeout expires — is ever classified as a timeout. Every
    other DBAPI failure is a DatabaseConnectionError. Empirically (see
    tests/database/test_conftest_setup_diagnostics.py, which drives each
    of these against a real PostgreSQL 18 server rather than assuming),
    psycopg gives statement-execution-time failures a distinctly typed
    exception (InsufficientPrivilege), but reports most *connection*-
    phase failures — authentication, a missing database — as a plain
    OperationalError with a descriptive message rather than a typed
    subclass, so those are classified from that message's text instead.
    An unrecognized case still gets a generic label — the underlying
    message is always included verbatim (redacted) in the built error
    regardless of whether this heuristic recognizes it, so nothing is
    ever lost even when the label is generic.
    """
    orig = getattr(cause, "orig", cause)

    if isinstance(orig, psycopg.errors.ConnectionTimeout):
        return DatabaseSetupTimeoutError, "connection timed out"
    if isinstance(orig, psycopg.errors.InsufficientPrivilege):
        return DatabaseConnectionError, "insufficient privilege"

    message = str(orig).lower()
    if "password authentication failed" in message or "authentication" in message:
        return DatabaseConnectionError, "authentication failed"
    if "permission denied" in message:
        return DatabaseConnectionError, "insufficient privilege"
    if "does not exist" in message:
        return DatabaseConnectionError, "database or role does not exist"
    if "ssl" in message or "tls" in message or "certificate" in message:
        return DatabaseConnectionError, "TLS/SSL error"
    if (
        "resolve host" in message
        or "getaddrinfo" in message
        or "name or service not known" in message
        or "name resolution" in message
    ):
        return DatabaseConnectionError, "DNS resolution failed"
    if "refused" in message or "closed the connection" in message or "reset by peer" in message:
        return DatabaseConnectionError, "connection refused or closed"
    return DatabaseConnectionError, "connection failed"


def _build_timeout_error(
    action: str, url: str | URL, timeout_seconds: float, cause: BaseException
) -> DatabaseSetupTimeoutError:
    """Builds the diagnostic for a *known* timeout — the caller already
    established this (subprocess.TimeoutExpired admits no other
    interpretation) rather than asking _classify_setup_failure() to
    guess. Reports the target host/database, the bound that was
    exceeded, and a concrete remediation — and a password never appears,
    whether from `url` itself or from the underlying driver/subprocess
    error text."""
    return DatabaseSetupTimeoutError(
        f"{action} against {_redact_database_url(url)} did not complete "
        f"within {timeout_seconds:g}s. tests/database and tests/scenario "
        "fail fast here instead of hanging indefinitely — confirm "
        "PostgreSQL is actually reachable at that host/port "
        "(docs/DEVELOPMENT.md §3: `docker compose up -d db` for the "
        "local/self-hosted default) and that DATABASE_URL/"
        "DND_AI_TEST_DATABASE_URL name the right target. "
        f"Underlying error: {_redact_secret(str(cause), url)}"
    )


def _build_connection_error(
    action: str, url: str | URL, cause: BaseException
) -> DatabaseSetupError:
    """Classifies a caught DBAPIError from a connection attempt or
    statement execution (via _classify_setup_failure()) and builds the
    matching diagnostic: DatabaseSetupTimeoutError only for a genuine
    connect_timeout expiry — which can happen here too, not only at the
    initial version check, since CREATE DATABASE/DROP DATABASE each open
    their own connection — or DatabaseConnectionError, clearly labeled by
    category, for everything else. Either way, the target and the
    underlying driver message are redacted the same way
    _build_timeout_error()'s are.
    """
    error_class, label = _classify_setup_failure(cause)
    if error_class is DatabaseSetupTimeoutError:
        return _build_timeout_error(action, url, _DB_CONNECT_TIMEOUT_SECONDS, cause)
    return DatabaseConnectionError(
        f"{action} against {_redact_database_url(url)} failed ({label}), "
        "not a timeout — check the credentials, host/port, database name, "
        "and role privileges named by DATABASE_URL/DND_AI_TEST_DATABASE_URL "
        "(docs/DEVELOPMENT.md §3). "
        f"Underlying error: {_redact_secret(str(cause), url)}"
    )


def _run_bounded_subprocess(
    args: Sequence[str],
    *,
    timeout_seconds: float,
    env: dict[str, str],
    url: str | URL,
    action: str,
) -> None:
    """subprocess.run(..., check=True) with a bounded timeout, translating
    a timeout into an actionable DatabaseSetupTimeoutError. A real,
    non-timeout failure (e.g. a genuine migration error) still raises
    subprocess.CalledProcessError unchanged — only the "it never
    finished" failure mode is translated here."""
    try:
        subprocess.run(
            list(args),
            check=True,
            cwd=REPO_ROOT,
            env=env,
            timeout=timeout_seconds,
        )
    except subprocess.TimeoutExpired as exc:
        raise _build_timeout_error(action, url, timeout_seconds, exc) from exc


def _run_alembic_upgrade(database_url: str) -> None:
    # sys.executable -m alembic rather than the "alembic" console-script
    # entry point: identical behavior, but doesn't depend on a separate
    # PATH-resolved executable existing/being runnable at all — the
    # interpreter running this test session is already known-good.
    _run_bounded_subprocess(
        [sys.executable, "-m", "alembic", "-c", str(ALEMBIC_INI), "upgrade", "head"],
        timeout_seconds=_MIGRATION_SUBPROCESS_TIMEOUT_SECONDS,
        env={**os.environ, "DATABASE_URL": database_url},
        url=database_url,
        action="alembic upgrade head",
    )


@pytest.fixture(scope="session")
def postgres_engine() -> Iterator[Engine]:
    """
    Session-scoped engine pointed at a throwaway database migrated to head,
    provisioned on whatever DATABASE_URL names — a local PostgreSQL server by
    default, or the AWS dev endpoint when that's what's configured. Fails
    loudly (never skips) when nothing is configured or the connected server
    is the wrong PostgreSQL major version — see DatabaseConfigurationError
    and UnsupportedPostgresVersionError above.
    """
    preprovisioned_url = os.environ.get("DND_AI_TEST_DATABASE_URL")
    if preprovisioned_url:
        engine = create_engine(preprovisioned_url, **_test_engine_kwargs())
        # The application installs its commit guard when it creates its engine (`get_engine`); the
        # test engine is the app's engine under `dependency_overrides`, so install it here too, not
        # lazily on the first write request, which would register listeners under a running thread.
        from dnd_ai.domain.authorization import install_authorization_guard

        install_authorization_guard(engine)
        try:
            _require_supported_postgres(engine)
            yield engine
        finally:
            engine.dispose()
        return

    admin_url_raw = os.environ.get("DATABASE_URL")
    if not admin_url_raw:
        raise _missing_database_configuration_error()

    admin_url = make_url(admin_url_raw)
    db_name = f"dnd_ai_test_{uuid.uuid4().hex[:12]}"
    test_url = admin_url.set(database=db_name)

    # Admin/cleanup engines below are deliberately left without pre-ping/
    # recycle: each is created, used for one or two short-lived
    # statements (CREATE DATABASE / DROP DATABASE), and disposed
    # immediately — never held open long enough to go stale, so that
    # protection would add overhead without addressing a real risk here.
    # They still get the same bounded connect_args() as every other engine
    # in this fixture, so an unreachable admin_url fails fast here too.
    admin_engine = create_engine(
        admin_url, isolation_level="AUTOCOMMIT", connect_args=_connect_args()
    )
    try:
        _require_supported_postgres(admin_engine)
        try:
            with admin_engine.connect() as conn:
                conn.execute(text(f'CREATE DATABASE "{db_name}"'))
        except DBAPIError as exc:
            raise _build_connection_error(
                "Creating the ephemeral test database", admin_url, exc
            ) from exc
    finally:
        admin_engine.dispose()

    # Everything from here must be inside try/finally: a failed migration
    # (which happened during development of this fixture) must not leave the
    # database it just created behind — orphans accumulate on a shared
    # instance otherwise, silently, since nothing else ever lists them.
    try:
        _run_alembic_upgrade(test_url.render_as_string(hide_password=False))

        engine = create_engine(test_url, **_test_engine_kwargs())
        # The application installs its commit guard when it creates its engine (`get_engine`); the
        # test engine is the app's engine under `dependency_overrides`, so install it here too, not
        # lazily on the first write request, which would register listeners under a running thread.
        from dnd_ai.domain.authorization import install_authorization_guard

        install_authorization_guard(engine)
        try:
            yield engine
        finally:
            engine.dispose()
    finally:
        # setup_already_failed must be read *before* attempting cleanup
        # below, while whatever exception is unwinding through this
        # `finally` (a migration timeout, a real migration error, a test
        # failure, or nothing at all) is still the active exception per
        # sys.exc_info() — cleanup's own failure must never silently
        # replace it.
        setup_already_failed = sys.exc_info()[0] is not None
        try:
            admin_engine = create_engine(
                admin_url, isolation_level="AUTOCOMMIT", connect_args=_connect_args()
            )
            try:
                with admin_engine.connect() as conn:
                    conn.execute(text(f'DROP DATABASE IF EXISTS "{db_name}" WITH (FORCE)'))
            finally:
                admin_engine.dispose()
        except DBAPIError as exc:
            cleanup_error = _build_connection_error(
                "Dropping the ephemeral test database", admin_url, exc
            )
            if setup_already_failed:
                # A real setup failure is already propagating (the usual
                # case being the same unreachable-server root cause this
                # cleanup attempt just hit too) — warn instead of raising,
                # so that original exception remains what the caller sees
                # per "show the real setup cause", not this one.
                print(f"WARNING: {cleanup_error}", file=sys.stderr)
            else:
                raise cleanup_error from exc


@pytest.fixture
def db_connection(postgres_engine: Engine) -> Iterator[Connection]:
    """
    Function-scoped connection wrapped in a transaction that always rolls back,
    so tests never leak state into each other within the shared session database.
    """
    with postgres_engine.connect() as connection:
        transaction = connection.begin()
        try:
            yield connection
        finally:
            transaction.rollback()


@pytest.fixture(autouse=True)
def _legacy_permissive_relationship_policy(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Most access tests build arbitrary relationship types with arbitrary
    capability mappings through the factories, which predates the Phase 15
    default-deny relationship policy (checkpoint 15.2A-1). They exercise the
    resolver's *mapping* mechanics, not the policy, so they run with the
    code-side matrix check relaxed to "the database mapping decides".

    Tests that exercise the real policy (the built-in matrix, default deny for
    custom types, inactive types) opt out with
    `@pytest.mark.real_relationship_policy`. Production code is never patched.
    """
    if request.node.get_closest_marker("real_relationship_policy") is not None:
        return
    monkeypatch.setattr(
        "dnd_ai.domain.access.relationship_capability_permitted",
        lambda type_code, capability_code: True,
    )


@pytest.fixture(autouse=True)
def _restore_production_relationship_defaults(request: pytest.FixtureRequest) -> Iterator[None]:
    """Many access tests commit pairs into the shared session database and
    delete them again by (type, capability), which would also delete the
    production defaults seeded by migration 114 for the built-in types. After
    any test that used the database, put the built-in types back to exactly the
    approved matrix so later tests (and the clean-install assertions) see the
    state a freshly migrated database has. Custom-type rows are left alone."""
    yield
    if "postgres_engine" not in request.fixturenames:
        return
    from dnd_ai.domain.access import BUILTIN_RELATIONSHIP_CAPABILITIES

    engine: Engine = request.getfixturevalue("postgres_engine")
    allowed = [
        (type_code, capability)
        for type_code, capabilities in BUILTIN_RELATIONSHIP_CAPABILITIES.items()
        for capability in sorted(capabilities)
    ]
    builtin = sorted(BUILTIN_RELATIONSHIP_CAPABILITIES)
    with engine.begin() as connection:
        connection.execute(
            text("""
                DELETE FROM security.character_relationship_type_capabilities rtc
                USING security.character_relationship_types rt, security.capabilities cap
                WHERE rt.character_relationship_type_id = rtc.character_relationship_type_id
                  AND cap.capability_id = rtc.capability_id
                  AND rt.code = ANY(CAST(:builtin AS text[]))
                  AND NOT ((rt.code, cap.code) IN (SELECT * FROM unnest(CAST(:types AS text[]), CAST(:caps AS text[]))))
            """),
            {"builtin": builtin, "types": [t for t, _ in allowed], "caps": [c for _, c in allowed]},
        )
        connection.execute(
            text("""
                INSERT INTO security.character_relationship_type_capabilities
                    (character_relationship_type_id, capability_id)
                SELECT rt.character_relationship_type_id, cap.capability_id
                FROM unnest(CAST(:types AS text[]), CAST(:caps AS text[])) AS allowed(type_code, cap_code)
                JOIN security.character_relationship_types rt ON rt.code = allowed.type_code
                JOIN security.capabilities cap ON cap.code = allowed.cap_code
                ON CONFLICT DO NOTHING
            """),
            {"types": [t for t, _ in allowed], "caps": [c for _, c in allowed]},
        )
