"""Persistent deadline diagnostics for the HTTP race harness (R01 S5-E2 E10 correction, design section 10).

Why this exists. Four-shard runs have stalled on a race test whose gated statement was never reached, with **no
non-idle backend** in `pg_stat_activity`, the request still running client-side, a different test each time, and
the file green when run alone. The old `activity_report` filters `state <> 'idle'`, so it cannot show a request that is
between transactions, waiting for a pool connection, or stuck in application code or the event loop. Those stalls are
**not** classified as flakes: their cause is unresolved, and this module only makes the next one diagnosable.

What it does. `deadline_message()` is called at every harness deadline *before* the assertion is raised (so while the
parked requests, the gate listeners and the pool are all still alive, before any teardown), and returns the text that
goes into the assertion message. It captures, each in its own best-effort collector:

* request completion and exception state (`Request`), per-request progress markers (checkout, checkin, last statements) recorded by class-level SQLAlchemy listeners that `install()` adds once per process and never removes;
* every thread's stack (test threads, the TestClient portal, anyio workers) and the stacks of the tasks of every open
  asyncio event loop the collector tracks (`gc.get_objects()`: a loop its owner froze is not scanned, and the number of
  frozen objects skipped is reported);
* the connection pool's status, which connections are checked out and by which thread, and the recent event tail;
* every live `StatementGate`: pattern, reached/released, backend pid, hit count, and whether its listener is still
  registered;
* the database: **all** backends of this database including idle and idle-in-transaction (state and transaction age,
  wait event, xid, blockers, query), their locks, and the deadlock counter, read through a **separate** direct
  connection (never the pool, which may be the thing that is exhausted);
* machine context: shard, CPU count, load sample, wall time since the session began;
* garbage collections: the process's long collection intervals (first section; evidence of an active collection,
  not of suspension).

Each section is read at its own instant, in the order listed in `deadline_report`; the gate section says so, because a
request that resumes after the deadline can reach its gate while the report is being taken. Requests, gates, checkouts,
events and event loops belong to the recording session (one per pytest session, `begin_session`) in which they
appeared; what an earlier or enclosing session left running is listed apart from the current session's.

The report is written to `$RUNNER_DEADLINE_DIAG_DIR` (the shard runner sets it per shard, inside the kept run
directory) or `<tempdir>/deadline-diagnostics/`, and its path is in the assertion message.

What it does not do. It never extends or retries a deadline, never skips, never reruns, and never raises: a collector
that fails is reported as failed and the others still run. The original assertion is raised unchanged.
"""

import asyncio
import collections
import gc
import itertools
import os
import re
import sys
import tempfile
import threading
import time
import traceback
import weakref
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, event
from sqlalchemy.pool import Pool as _PoolClass

_SESSION_START = time.monotonic()
#: (monotonic time, kind, thread, backend pid, detail, recording session)
_EVENTS: collections.deque[tuple[float, str, str, int | None, str, int | None]] = collections.deque(
    maxlen=4000
)
_CHECKED_OUT: dict[int, dict[str, Any]] = {}
_LOCK = threading.Lock()
_INSTALLED = False

# -- cyclic garbage collections (diagnostics only) --------------------------------------------------------------------
#
# What is measured: for each collection, the interval between its `gc.callbacks` start and stop calls. During that
# interval the collector usually holds the GIL, but not always: a finalizer or another callback can release it (block,
# sleep, wait on I/O), and other threads then run. An interval is therefore evidence of an active collection, NOT proof
# that the process was suspended, and no harness deadline is credited with it. (The C11 E4 investigation, 2026-11-30:
# a 17.09 s interval coincided with a failed 15 s gate wait; accumulated garbage is now collected before each race test
# starts, `tests.http_race_support.settle_before_race_test`.) Only completed intervals are summed, so the total never
# goes backwards; a collection still in progress is reported separately by its start time.
GC_LONG_COLLECTION = 0.5
#: (completed seconds, start of the collection in progress or None), replaced as one tuple (atomic under the GIL).
_GC_STATE: list[tuple[float, float | None]] = [(0.0, None)]
_GC_LONG: collections.deque[tuple[float, float, int, str, int]] = collections.deque(maxlen=64)


def _on_gc(phase: str, info: dict[str, Any]) -> None:
    total, started = _GC_STATE[0]
    if phase == "start":
        _GC_STATE[0] = (total, time.monotonic())
        return
    end = time.monotonic()
    took = end - started if started is not None else 0.0
    _GC_STATE[0] = (total + took, None)
    if took >= GC_LONG_COLLECTION:
        _GC_LONG.append(
            (
                end,
                took,
                int(info.get("generation", -1)),
                threading.current_thread().name,
                int(info.get("collected", -1)),
            )
        )


def gc_completed_seconds() -> float:
    """The summed start-to-stop intervals of every collection completed since `install()`. Monotonic: it changes only
    when a stop callback adds a finished interval, and it never includes a collection in progress."""
    return _GC_STATE[0][0]


def gc_in_progress_since() -> float | None:
    """The monotonic start of a collection whose stop callback has not run yet, or None."""
    return _GC_STATE[0][1]


#: Live harness objects, registered by their constructors (weakly: a finished test drops out).
LIVE_GATES: "weakref.WeakSet[Any]" = weakref.WeakSet()
LIVE_REQUESTS: "weakref.WeakSet[Any]" = weakref.WeakSet()
LIVE_ENGINES: "weakref.WeakSet[Engine]" = weakref.WeakSet()


def _pid(dbapi_connection: Any) -> int | None:
    try:
        return int(dbapi_connection.info.backend_pid)
    except Exception:  # noqa: BLE001 - a diagnostic never raises
        return None


# -- recording sessions -----------------------------------------------------------------------------------------------
#
# The listeners and the collection callback are process-level: `install()` adds them once and nothing removes them.
# Removing a class-level SQLAlchemy listener mutates the listener collection that every engine iterates while it
# dispatches, so a worker still inside a dispatch (a retained request, a nested session's outer test) would fail with
# "deque mutated during iteration" (S01 plan 12.9). Instead, what they record is scoped: each pytest session is a
# recording session, begun and ended explicitly by its owner (`begin_session` / `end_session`, tests/conftest.py, keyed
# by the session's config), and nested sessions stack. Every checkout, event, request, gate and event loop is tagged
# with the session current when it appeared, and a report lists the current session's apart from anything an earlier
# (or enclosing) session left running. A checkin is always seen, whenever it happens, so a retained worker that finishes
# between sessions leaves no checkout behind.
_SESSIONS: list[
    tuple[object, int, "weakref.WeakSet[Any]"]
] = []  # (owner, id, loops open at its start), innermost last
_SESSION_IDS = itertools.count(1)


def _open_loops() -> list[asyncio.AbstractEventLoop]:
    return [
        o
        for o in gc.get_objects()
        if isinstance(o, asyncio.AbstractEventLoop) and not o.is_closed()
    ]


def begin_session(owner: object) -> int:
    """Begins (or, if `owner` already has one, keeps) the recording session of `owner`, innermost from now on."""
    with _LOCK:
        for existing, session, _loops in _SESSIONS:
            if existing is owner:
                return session
    before: weakref.WeakSet[Any] = weakref.WeakSet(_open_loops())
    with _LOCK:
        session = next(_SESSION_IDS)
        _SESSIONS.append((owner, session, before))
    return session


def end_session(owner: object) -> int | None:
    """Ends `owner`'s recording session, wherever it is in the stack: an enclosing session stays current for its own
    owner. Touches no listener. Returns the ended session's id, or None if `owner` had none. When none remains, the
    event tail is dropped."""
    with _LOCK:
        ended = [session for existing, session, _loops in _SESSIONS if existing is owner]
        _SESSIONS[:] = [entry for entry in _SESSIONS if entry[0] is not owner]
        if not _SESSIONS:
            _EVENTS.clear()
    return ended[0] if ended else None


def _innermost() -> tuple[object, int, "weakref.WeakSet[Any]"] | None:
    try:
        return _SESSIONS[-1]
    except IndexError:  # none, or the last one ended concurrently
        return None


def current_session() -> int | None:
    """The innermost recording session's id, or None outside any."""
    entry = _innermost()
    return entry[1] if entry is not None else None


def active_sessions() -> int:
    return len(_SESSIONS)


def _is_current(session: int | None) -> bool:
    """Whether something tagged `session` belongs to the current session (outside any session, everything does)."""
    current = current_session()
    return current is None or session == current


def _loops_before_current() -> "weakref.WeakSet[Any]":
    entry = _innermost()
    return entry[2] if entry is not None else weakref.WeakSet()


def register(registry: "weakref.WeakSet[Any]", obj: Any) -> None:
    """Registers a harness request or gate in `registry`, tagged with the current session. The hooks must already be
    installed: the race harness is supported only under pytest, where tests/conftest.py installs them at
    `pytest_sessionstart`, before collection and before any test runs a worker. Installing them later (on first use,
    or on the harness's first import) would add class-level listeners while another thread may be iterating them."""
    if not _INSTALLED:
        raise RuntimeError(
            "the deadline report's hooks are not installed: the race harness is supported only in a pytest session, "
            "where tests/conftest.py installs them at pytest_sessionstart (tests.deadline_diagnostics.install)"
        )
    obj.diagnostic_session = current_session()
    registry.add(obj)


def _record(kind: str, pid: int | None, detail: str = "") -> None:
    _EVENTS.append(
        (time.monotonic(), kind, threading.current_thread().name, pid, detail, current_session())
    )


def _on_checkout(dbapi_connection: Any, record: Any, proxy: Any) -> None:
    pid = _pid(dbapi_connection)
    with _LOCK:
        _CHECKED_OUT[id(record)] = {
            "pid": pid,
            "thread": threading.current_thread().name,
            "since": time.monotonic(),
            "last": "",
            "session": current_session(),
        }
    _record("checkout", pid)


def _on_checkin(dbapi_connection: Any, record: Any) -> None:
    with _LOCK:
        _CHECKED_OUT.pop(id(record), None)
    _record("checkin", _pid(dbapi_connection) if dbapi_connection is not None else None)


def _on_detach(dbapi_connection: Any, record: Any) -> None:
    """A detached connection (`Connection.detach()`) leaves its pool and never checks in: it is no longer a checkout."""
    with _LOCK:
        _CHECKED_OUT.pop(id(record), None)
    _record("detach", _pid(dbapi_connection) if dbapi_connection is not None else None)


def _on_execute(conn: Any, cursor: Any, statement: Any, *rest: Any) -> None:
    head = " ".join(str(statement).split())[:120]
    pid = None
    try:
        pid = _pid(conn.connection.driver_connection)
        with _LOCK:
            entry = _CHECKED_OUT.get(id(conn.connection._connection_record))
            if entry is not None:
                entry["last"] = head
    except Exception:  # noqa: BLE001
        pass
    _record("execute", pid, head)


def install() -> None:
    """Install the class-level progress listeners and the collection callback once per process. Idempotent and never
    undone: what they record is scoped by recording session (`begin_session`), never by adding and removing them.
    Cheap: a bounded ring buffer, two clock reads per collection."""
    global _INSTALLED
    if _INSTALLED:
        return
    # Each hook is added only if missing, and `_INSTALLED` is set only once all are in place, so an installation
    # interrupted part-way is completed by the next call rather than left partial for the interpreter's lifetime.
    for target, name, fn in (
        (_PoolClass, "checkout", _on_checkout),
        (_PoolClass, "checkin", _on_checkin),
        (_PoolClass, "detach", _on_detach),
        (Engine, "before_cursor_execute", _on_execute),
    ):
        if not event.contains(target, name, fn):
            event.listen(target, name, fn)
    # collection intervals for the report (`gc_completed_seconds`)
    if _on_gc not in gc.callbacks:
        gc.callbacks.append(_on_gc)
    _INSTALLED = True
    # No class-level `commit`/`rollback` listeners: they would add an entry to every engine's `dispatch.commit`, which
    # tests/database/test_authorization_plan_guard.py counts (exactly one: the authorization guard's). A checkin marks
    # the end of a connection's transaction instead.


# -- collectors (each returns text; any exception is caught by `deadline_report`) -----------------------------------


def _requests_section(requests: Iterable[Any]) -> str:
    given = list(requests)
    registered = sorted(LIVE_REQUESTS, key=lambda r: r.started)
    seen = given or [r for r in registered if _is_current(getattr(r, "diagnostic_session", None))]
    earlier = (
        []
        if given
        else [r for r in registered if not _is_current(getattr(r, "diagnostic_session", None))]
    )
    now = time.monotonic()
    frames = sys._current_frames()
    lines: list[str] = []
    for r in seen:
        lines.append(
            f"- {r.name}: done={r.done.is_set()} started={now - r.started:.2f}s ago "
            f"ended={(now - r.ended):.2f}s ago error={r.error!r} result={getattr(r.result, 'status_code', r.result)!r}"
            if r.ended is not None
            else f"- {r.name}: done={r.done.is_set()} started={now - r.started:.2f}s ago, STILL RUNNING "
            f"error={r.error!r}"
        )
        ident = getattr(r, "thread_ident", None)
        if ident is not None and ident in frames and not r.done.is_set():
            lines.append(
                "    stack:\n"
                + _indent("".join(traceback.format_stack(frames[ident], limit=30)), 6)
            )
    found = "\n".join(lines) or "(no live requests registered in this session)"
    if (
        earlier
    ):  # retained by an earlier (or an enclosing) session: not this session's, listed apart
        found += "\nstill registered from an earlier session (not this session's):\n" + "\n".join(
            f"  - {r.name}: done={r.done.is_set()} started={now - r.started:.2f}s ago"
            for r in earlier
        )
    return found


def _indent(text: str, n: int) -> str:
    pad = " " * n
    return "\n".join(pad + line for line in text.rstrip().splitlines())


def _threads_section() -> str:
    frames = sys._current_frames()
    lines = []
    for t in threading.enumerate():
        lines.append(f"- thread {t.name!r} ident={t.ident} daemon={t.daemon} alive={t.is_alive()}")
        frame = frames.get(t.ident) if t.ident is not None else None
        if frame is not None:
            lines.append(_indent("".join(traceback.format_stack(frame, limit=25)), 6))
    return "\n".join(lines)


def _loop_lines(loop: Any, *, frames: bool) -> list[str]:
    try:
        tasks = list(asyncio.all_tasks(loop))
    except Exception as exc:  # noqa: BLE001 - another thread's loop: best effort
        return [f"- loop {id(loop):#x} running={loop.is_running()}: tasks unavailable ({exc!r})"]
    lines = [f"- loop {id(loop):#x} running={loop.is_running()} tasks={len(tasks)}"]
    for task in tasks[:40]:
        lines.append(f"    {task!r}")
        if frames:
            for frame in task.get_stack(limit=6):
                lines.append(
                    f"      at {frame.f_code.co_filename}:{frame.f_lineno} in {frame.f_code.co_name}"
                )
    return lines


def _tasks_section() -> str:
    """Open event loops and their tasks. Coverage: the loops `gc.get_objects()` returns, which are the loops the
    collector tracks and that are not frozen; a loop its owner froze (`gc.freeze()`) is not scanned and is counted
    instead. Loops already open when the current session began are listed apart, as an earlier session's."""
    before = _loops_before_current()
    lines: list[str] = []
    earlier: list[str] = []
    for obj in _open_loops():
        if obj in before:
            earlier.extend(_loop_lines(obj, frames=False))
        else:
            lines.extend(_loop_lines(obj, frames=True))
    found = "\n".join(lines) or "(no open asyncio event loop reachable from this session)"
    if earlier:
        found += (
            "\nloops open before this session began (an earlier session's, not this session's):\n"
            + "\n".join(earlier)
        )
    frozen = gc.get_freeze_count()
    if frozen:  # `gc.get_objects()` omits frozen objects; the harness freezes nothing, but a caller may have
        found += f"\n({frozen} frozen objects were not scanned: a loop frozen by its owner is not listed)"
    return found


def _engines(engine: Engine | None) -> list[Engine]:
    found: list[Engine] = [engine] if engine is not None else []
    for gate in list(LIVE_GATES):
        e = getattr(gate, "engine", None)
        if e is not None and e not in found:
            found.append(e)
    return found


def _pool_section(engines: list[Engine]) -> str:
    now = time.monotonic()
    lines = []
    for e in engines:
        lines.append(f"- engine {e.url.render_as_string(hide_password=True)}: {e.pool.status()}")
    with _LOCK:
        held = list(_CHECKED_OUT.values())
    mine = [h for h in held if _is_current(h["session"])]
    others = [h for h in held if not _is_current(h["session"])]

    def describe(h: dict[str, Any]) -> str:
        return f"    pid={h['pid']} thread={h['thread']!r} held {now - h['since']:.2f}s last={h['last']!r}"

    # Checkouts and events are attributed to the session current when they happen. A worker an earlier session left
    # running can resume and check out again now; its work then looks like this session's. That cannot be told apart
    # here, so the report says so instead of presenting the attribution as exact.
    still_running = [
        r
        for r in list(LIVE_REQUESTS)
        if not r.done.is_set() and not _is_current(getattr(r, "diagnostic_session", None))
    ]
    if still_running:
        lines.append(
            f"- attribution is approximate: {len(still_running)} request(s) from an earlier session are still "
            f"running ({', '.join(r.name for r in still_running)}); checkouts and events below are attributed to "
            "the session current when they happened, and may include theirs:"
        )
    lines.append(f"- {len(mine)} connection(s) checked out in this session:")
    lines.extend(describe(h) for h in mine)
    if others:
        lines.append(
            f"- {len(others)} connection(s) still checked out by an earlier session's worker "
            "(not this session's):"
        )
        lines.extend(describe(h) for h in others)
    lines.append("- recent events of this session (oldest first):")
    events = [e for e in list(_EVENTS) if _is_current(e[5])]
    for stamp, kind, thread, pid, detail, _session in events[-40:]:
        lines.append(f"    -{now - stamp:7.2f}s {kind:<8} thread={thread!r} pid={pid} {detail}")
    return "\n".join(lines)


def _gates_section() -> str:
    now = time.monotonic()
    lines = []
    for g in list(LIVE_GATES):
        try:
            registered = event.contains(g.engine, "before_cursor_execute", g._hook)
        except Exception as exc:  # noqa: BLE001
            registered = f"unknown ({exc!r})"
        reached_at = getattr(g, "reached_at", None)
        lines.append(
            f"- {type(g).__name__} pattern={g.pattern.pattern!r} reached={g.reached.is_set()} "
            f"released={g.resume.is_set()} pid={g.pid} fired={g._fired} seen={getattr(g, 'seen', None)}/"
            f"{getattr(g, 'n', getattr(g, 'expected', None))} armed {now - g.armed_at:.2f}s ago "
            f"reached_at={'+%.2fs after arming' % (reached_at - g.armed_at) if reached_at is not None else None} "
            f"matched={g.matched!r} listener_registered={registered}"
            + (
                ""
                if _is_current(getattr(g, "diagnostic_session", None))
                else " (from an earlier session)"
            )
        )
    # This section is read live, at its own instant, after the database section: a request that resumes after the
    # deadline (for example when a collection pause ends) can reach the gate between the headline and this line.
    return (
        f"(captured {now - _SESSION_START:.2f}s into the session; the state at this instant, not at the deadline)\n"
        + ("\n".join(lines) or "(no live gates)")
    )


def _gc_section() -> str:
    now = time.monotonic()
    in_progress = gc_in_progress_since()
    lines = [
        f"completed collection intervals since install: {gc_completed_seconds():.2f}s in total; "
        + (
            f"a collection IN PROGRESS since {now - in_progress:.2f}s ago"
            if in_progress is not None
            else "no collection in progress"
        )
        + f"; {gc.get_freeze_count()} objects frozen by their owner (the harness freezes nothing)",
        f"intervals of at least {GC_LONG_COLLECTION}s, most recent last (start-to-stop callback intervals: evidence of "
        "an active collection; other threads can run during one if a finalizer or callback releases the GIL):",
    ]
    for end, took, generation, thread, collected in list(_GC_LONG)[-20:]:
        lines.append(
            f"  ended {now - end:7.2f}s ago, lasted {took:6.2f}s (from {now - end + took:7.2f}s ago) "
            f"generation={generation} thread={thread!r} collected={collected}"
        )
    if len(lines) == 2:
        lines.append("  (none)")
    return "\n".join(lines)


_ACTIVITY = """
SELECT pid, state, wait_event_type, wait_event, backend_xid::text AS xid,
       round(extract(epoch FROM now() - xact_start)::numeric, 2) AS xact_s,
       round(extract(epoch FROM now() - state_change)::numeric, 2) AS state_s,
       pg_blocking_pids(pid) AS blockers, application_name,
       left(regexp_replace(query, '[[:space:]]+', ' ', 'g'), 200) AS q
FROM pg_stat_activity
WHERE datname = current_database() AND pid <> pg_backend_pid()
ORDER BY xact_start NULLS LAST, pid
"""
_LOCKS = """
SELECT l.pid, l.locktype, l.mode, l.granted, COALESCE(l.relation::regclass::text, l.transactionid::text, l.objid::text) AS what
FROM pg_locks l JOIN pg_stat_activity a ON a.pid = l.pid
WHERE a.datname = current_database() AND a.pid <> pg_backend_pid() AND l.locktype <> 'virtualxid'
ORDER BY l.pid, l.granted DESC LIMIT 300
"""


def _database_section(engines: list[Engine]) -> str:
    import psycopg

    if not engines:
        return "(no engine known: nothing to ask the database)"
    url = engines[0].url.set(drivername="postgresql").render_as_string(hide_password=False)
    out: list[str] = []
    # a direct connection: never the pool (it may be exhausted), never longer than a few seconds
    with psycopg.connect(
        url, connect_timeout=5, options="-c statement_timeout=5000", autocommit=True
    ) as c:
        out.append("backends (ALL states, including idle and idle in transaction):")
        for r in c.execute(_ACTIVITY):
            out.append(
                f"  pid={r[0]} {r[1]} wait={r[2]}/{r[3]} xid={r[4]} xact={r[5]}s state={r[6]}s "
                f"blockers={list(r[7])} app={r[8]!r} q={r[9]!r}"
            )
        out.append("locks:")
        for r in c.execute(_LOCKS):
            out.append(f"  pid={r[0]} {r[1]} {r[2]} granted={r[3]} {r[4]}")
        deadlocks = c.execute(
            "SELECT deadlocks FROM pg_stat_database WHERE datname = current_database()"
        ).fetchone()
        out.append(f"deadlock counter: {deadlocks[0] if deadlocks else None}")
    return "\n".join(out)


def _machine_section() -> str:
    try:
        load: Any = os.getloadavg()
    except (AttributeError, OSError):
        try:
            import psutil  # type: ignore[import-not-found]

            load = f"cpu_percent={psutil.cpu_percent(interval=0.2)}"
        except Exception:  # noqa: BLE001
            load = "unavailable on this platform"
    return (
        f"shard={os.environ.get('CI_TEST_SHARD')} cpus={os.cpu_count()} load={load} "
        f"since_session_start={time.monotonic() - _SESSION_START:.1f}s "
        f"test={os.environ.get('PYTEST_CURRENT_TEST')}"
    )


# -- the report ----------------------------------------------------------------------------------------------------


def diagnostics_dir() -> Path:
    configured = os.environ.get("RUNNER_DEADLINE_DIAG_DIR")
    return Path(configured) if configured else Path(tempfile.gettempdir()) / "deadline-diagnostics"


def deadline_report(
    reason: str, *, engine: Engine | None = None, requests: Iterable[Any] = ()
) -> tuple[str, Path | None]:
    """Collect everything, write it to a file, return (text, path). Never raises; a failed collector is reported."""
    engines = _engines(engine)
    collectors: list[tuple[str, Callable[[], str]]] = [
        ("garbage collections (start-to-stop intervals)", _gc_section),
        ("request completion and exception state", lambda: _requests_section(requests)),
        (
            "database activity (all backends, locks, deadlock counter)",
            lambda: _database_section(engines),
        ),
        ("gate and listener state", _gates_section),
        ("connection pool and checkout state", lambda: _pool_section(engines)),
        ("thread stacks", _threads_section),
        ("asyncio tasks", _tasks_section),
        ("machine context", _machine_section),
    ]
    parts = [f"DEADLINE DIAGNOSTICS: {reason}", f"test: {os.environ.get('PYTEST_CURRENT_TEST')}"]
    for title, collect in collectors:
        try:
            body = collect()
        except BaseException as exc:  # noqa: BLE001 - the report must survive any single collector
            body = f"[collector failed: {exc!r}]\n{traceback.format_exc(limit=3)}"
        parts.append(f"== {title} ==\n{body}")
    text = "\n\n".join(parts) + "\n"
    path: Path | None = None
    try:
        directory = diagnostics_dir()
        directory.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        name = re.sub(
            r"[^A-Za-z0-9._-]+",
            "_",
            (os.environ.get("PYTEST_CURRENT_TEST") or "no-test").split(" ")[0],
        )
        path = directory / f"{stamp}-{name[:150]}-{os.getpid()}-{threading.get_ident() % 10000}.txt"
        path.write_text(text, encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        text += f"\n[report could not be written: {exc!r}]\n"
    return text, path


def deadline_message(
    reason: str, *, engine: Engine | None = None, requests: Iterable[Any] = ()
) -> str:
    """The text appended to a harness assertion: the report's path and its most useful sections inline."""
    try:
        text, path = deadline_report(reason, engine=engine, requests=requests)
    except BaseException as exc:  # noqa: BLE001 - belt and braces: never mask the real failure
        return f"[deadline diagnostics unavailable: {exc!r}]"
    inline = text if path is None else text[:6000]
    where = f"report file: {path}" if path is not None else "report file: (not written)"
    return f"\n{where}\n{inline}"
