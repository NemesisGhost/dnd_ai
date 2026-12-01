"""Synchronization for real HTTP races (P03-A A5a RA1 and A5b R1/R2).

`tests/lock_race_support.py::LockRace.pause` stops a worker by *thread name*, which cannot name a
`TestClient` request: the route runs on the client's portal and a thread-pool thread. `StatementGate`
keys on the SQL instead. It stops the first request statement that matches `pattern`, on whichever
thread runs it, *before* the statement executes, so the request still holds every lock it took earlier
and none it would take next. It records the stopped request's backend pid so a test can observe, through
`pg_blocking_pids`, that a second request is genuinely waiting on it before anything is released.

The gate fires once, is removed on exit, and releases an unreleased request on exit so nothing is left
stuck. Arm one gate, wait for it to be reached, then start the competing request: the competitor must
not match the pattern.
"""

import contextlib
import gc
import sys
import threading
import time
import uuid
from collections.abc import Callable
from typing import Any

from sqlalchemy import Engine, event, text

from tests import deadline_diagnostics as diagnostics

WAIT_SECONDS = 15.0
#: How long a second marker waits for a first one that is still publishing before it gives up (`Arrival.mark`).
MARK_LOCK_SECONDS = WAIT_SECONDS

# Progress listeners (checkout/checkin, statements, collections) for the deadline report; idempotent. They are removed
# when the pytest session ends (`end_session`) and installed again by the next race test's settle.
diagnostics.install()

#: (node id, duration, monotonic end) of the last settle before a race test's setup.
_LAST_SETTLE: list[tuple[str, float, float] | None] = [None]
_USES: dict[str, bool] = {}


def uses_race_harness(module: Any, _seen: frozenset[str] = frozenset()) -> bool:
    """Whether a test module uses this harness, directly or through another test module: one of its globals comes from
    this module, is a `StatementGate` subclass, or comes from (or is) a `tests` module that itself uses it."""
    name = getattr(module, "__name__", "")
    if name in _USES:
        return _USES[name]
    if name == __name__:
        return True
    if not name.startswith("tests") or name in _seen:
        return False
    found = False
    for value in list(vars(module).values()):
        if isinstance(value, type) and issubclass(value, StatementGate):
            found = True
        else:
            origin = (
                value.__name__
                if isinstance(value, type(sys))
                else getattr(value, "__module__", None)
            )
            other = sys.modules.get(origin) if isinstance(origin, str) and origin != name else None
            found = other is not None and uses_race_harness(other, _seen | {name})
        if found:
            break
    _USES[name] = found
    return found


def settle_before_race_test(item: Any) -> float | None:
    """Called first in every test's setup (tests/conftest.py, `tryfirst`), before its fixtures and body. For a test whose
    module uses this harness it runs one full collection (`gc.collect()`), so that garbage accumulated by earlier tests
    is collected before anything the test times or sets up, and not inside a bounded race. In the C11 E4 investigation
    (2026-11-30) long shard processes accumulated so much cyclic garbage (the race tests build an application per call)
    that one collection lasted 17 s inside a 15 s gate wait. Settling here removes that accumulated debt; it does not
    bound a collection the test itself triggers, and no deadline is credited with collection time. Settling inside the
    test instead (on entering a gate) moved time-based setup, such as a role that expires two seconds after it is
    created, relative to the race; this is why it happens before the test starts, and before its fixtures.

    It changes nothing it does not own: the automatic-collection setting, the thresholds and the objects a caller froze
    (`gc.freeze()`; a collection skips them) are left as they were, and nothing is frozen, so the deadline report still
    finds every live object (asyncio loops and tasks included). Cost: a full collection walks every tracked object, and
    late in a shard process that is millions of long-lived ones, before each of about 2,500 race tests (S01 plan section
    12.8 records the full-run times). The progress listeners are installed again if a previous session removed them."""
    module = getattr(item, "module", None)
    if module is None or not uses_race_harness(module):
        return None
    diagnostics.install()
    started = time.monotonic()
    gc.collect()
    ended = time.monotonic()
    _LAST_SETTLE[0] = (item.nodeid, ended - started, ended)
    return ended - started


def last_settle() -> tuple[str, float, float] | None:
    """(node id, duration, monotonic end) of the most recent settle before a race test, or None."""
    return _LAST_SETTLE[0]


def end_session() -> None:
    """Called when the pytest session ends, whether it passed, failed or was interrupted (tests/conftest.py,
    `pytest_unconfigure`): removes what this harness added to the interpreter (the collection callback and the
    class-level SQLAlchemy listeners of the deadline report) and forgets this session's settle state."""
    diagnostics.uninstall()
    _LAST_SETTLE[0] = None
    _USES.clear()


class Arrival:
    """When a gate was first reached, published explicitly.

    `mark()` reads the clock (the arrival time), signals `event`, and only then **publishes** the time: one assignment,
    which is the commit point. An arrival exists for an observer only once published; `at()` returns the published time
    or None and takes no lock, so an observer never waits on a marker. If the marker is interrupted before it publishes
    (an exception or an asynchronous interruption inside `event.set()`), nothing is published and a signal it may have
    set is withdrawn: the attempt fails closed and leaves nothing half-done, so a later mark starts over. The first
    published mark wins; later marks return its time. Markers serialize on a lock that a second marker waits for at
    most `MARK_LOCK_SECONDS` (it then gives up, publishing nothing of its own). `clock` is `time.monotonic` except in
    tests of the boundaries."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._marking = threading.Lock()
        self._published: float | None = None
        self._committed = threading.Event()  # set after publication: what an observer waits on
        self.event = threading.Event()  # the public signal (`StatementGate.reached`)

    def mark(self) -> float | None:
        """Publishes the arrival (first mark only) and returns the published time, or None if none is published."""
        if not self._marking.acquire(timeout=MARK_LOCK_SECONDS):
            return self._published
        try:
            if self._published is None:
                at = self._clock()
                try:
                    self.event.set()
                    self._published = at
                except BaseException:
                    if self._published is None:
                        self.event.clear()
                    raise
                self._committed.set()
            return self._published
        finally:
            self._marking.release()

    def at(self) -> float | None:
        """The published arrival time, or None. Lock-free: one read of the committed value."""
        return self._published

    def wait_published(self, timeout: float) -> bool:
        """Waits up to `timeout` seconds for a publication; whether one has been made."""
        return self._committed.wait(timeout) or self._published is not None


def await_arrival(arrival: Arrival, deadline: float) -> tuple[bool, float | None, float]:
    """Waits until `arrival` is published or the monotonic `deadline` passes, then judges the published arrival by its
    own time. Returns (on_time, arrived_at, observed_at).

    Two times are kept apart. The **arrival deadline** is the bound: an arrival is on time exactly when it was marked at
    or before `deadline` and is published when this thread looks; a gate first reached after the deadline fails even if
    the observer finds it published by the time it wakes, and a gate reached and published before the deadline passes
    even if the observer wakes late. A signal without a publication (an interrupted marker, or `event` set directly) is
    never an arrival. The **observation time** (`observed_at`) is when this thread could look; it is reported, never used
    in the verdict, and nothing here can bound it: a thread that cannot run (another holds the GIL, the process is
    descheduled) observes late. A thread that can run is never held by a marker: it reads the published value without a
    lock, so a marker that stalls before publishing is judged unpublished at the deadline. Every time is one
    `time.monotonic()` clock."""
    while arrival.at() is None:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        arrival.wait_published(remaining)
    arrived_at = arrival.at()
    return (arrived_at is not None and arrived_at <= deadline), arrived_at, time.monotonic()


def activity_report(engine: Engine) -> str:
    """What every non-idle backend of this database is doing, for a failed wait's message: pid, state,
    wait event, transaction and state age, blockers and the statement. A diagnostic only; a failure to
    take it is reported, never raised."""
    try:
        with engine.connect() as connection:
            rows = connection.execute(
                text(
                    "SELECT pid, state, wait_event_type, wait_event, "
                    "round(extract(epoch FROM now() - xact_start)::numeric, 2) AS xact_s, "
                    "round(extract(epoch FROM now() - state_change)::numeric, 2) AS state_s, "
                    "pg_blocking_pids(pid) AS blockers, "
                    "left(regexp_replace(query, '[[:space:]]+', ' ', 'g'), 150) AS q "
                    "FROM pg_stat_activity WHERE datname = current_database() "
                    "AND pid <> pg_backend_pid() AND state <> 'idle' ORDER BY xact_start NULLS LAST"
                )
            ).all()
    except Exception as exc:  # noqa: BLE001 - diagnostics must not mask the failure
        return f"[activity report unavailable: {exc!r}]"
    lines = [
        f"  pid={r.pid} {r.state} wait={r.wait_event_type}/{r.wait_event} xact={r.xact_s}s "
        f"state={r.state_s}s blockers={list(r.blockers)} q={r.q!r}"
        for r in rows
    ]
    return "backends:\n" + ("\n".join(lines) if lines else "  (none non-idle)")


class GateExpired(AssertionError):
    """A strict `StatementGate` was never released inside its hold budget. Raised **in the parked request**, so it fails
    visibly instead of proceeding as if the test had released it."""


class StatementGate:
    """Stops the first matching statement. By default the hold is `WAIT_SECONDS` and an unreleased gate then lets the
    request proceed (unchanged); the proceed is now *recorded* (`expired`, `released_by == "timeout"`).

    `hold_seconds` sets the budget, and `strict=True` makes an expired hold fail the parked request with `GateExpired`
    instead of letting it run on. A test whose gate must outlive a wait it is still establishing (for example, a second
    request that must be observed blocked behind the parked one) uses both: the hold is then longer than that wait by a
    stated margin, and a hold that nevertheless runs out is an error, never a silent release.

    Arrival. The gate must be reached by `armed_at + WAIT_SECONDS` (`wait_reached`). Reaching it is published by
    `_signal_reached`, which a subclass's own hook must call instead of setting `reached` itself: an arrival exists only
    once published with its time (`Arrival`). Accumulated garbage is collected before the test starts
    (`settle_before_race_test`), never inside it."""

    def __init__(
        self,
        engine: Engine,
        pattern: str,
        *,
        hold_seconds: float | None = None,
        strict: bool = False,
        cleanup_seconds: float | None = None,
    ) -> None:
        import re

        self.engine = engine
        self.pattern = re.compile(pattern)
        self.arrival = Arrival()
        self.reached = self.arrival.event
        self.resume = threading.Event()
        self.pid: int | None = None
        self.matched: str | None = None
        self.armed_at = time.monotonic()
        self.hold_seconds = WAIT_SECONDS if hold_seconds is None else hold_seconds
        self.strict = strict
        self.expired = False
        self.released_by: str | None = None
        # workers (`Request`s) that must have finished before the listener may be removed (`track`)
        self.cleanup_seconds = WAIT_SECONDS if cleanup_seconds is None else cleanup_seconds
        self._tracked: list[Any] = []
        self.listener_retained = False
        self.listener_removed = threading.Event()
        self._fired = False
        diagnostics.LIVE_GATES.add(self)

    @property
    def reached_at(self) -> float | None:
        """When the gated statement was first reached (monotonic), or None."""
        return self.arrival.at()

    def _signal_reached(self) -> None:
        """Publishes that the gate is reached, with its time (`Arrival.mark`)."""
        self.arrival.mark()

    def describe(self) -> str:
        reached = (
            f"reached after {self.reached_at - self.armed_at:.2f}s on pid {self.pid}"
            if self.reached_at is not None
            else f"not reached after {time.monotonic() - self.armed_at:.2f}s"
        )
        held = (f"released by {self.released_by}" if self.released_by else "not released") + (
            ", EXPIRED" if self.expired else ""
        )
        return (
            f"gate {self.pattern.pattern!r}: {reached}; statement={self.matched!r}; "
            f"hold={self.hold_seconds:.0f}s strict={self.strict}, {held}"
        )

    def _hook(self, conn: Any, cursor: Any, statement: Any, *_: Any) -> None:
        if self._fired or not self.pattern.search(" ".join(str(statement).split())):
            return
        self._fired = True
        self.pid = conn.connection.driver_connection.info.backend_pid
        self.matched = " ".join(str(statement).split())[:150]
        self._signal_reached()
        if self.resume.wait(self.hold_seconds):
            self.released_by = "test"
            return
        self.expired = True
        self.released_by = "timeout"
        if self.strict:
            raise GateExpired(
                f"the gate was never released inside {self.hold_seconds}s: {self.describe()}"
            )

    def __enter__(self) -> "StatementGate":
        event.listen(self.engine, "before_cursor_execute", self._hook)
        return self

    def track(self, request: Any) -> Any:
        """Registers a request worker that uses this gate's listener. `__exit__` releases the gate, waits (bounded by
        `cleanup_seconds`, in total) for every tracked worker to finish, and removes the listener only then."""
        self._tracked.append(request)
        return request

    def _remove_listener(self) -> None:
        with contextlib.suppress(Exception):  # already removed, or the engine was disposed
            event.remove(self.engine, "before_cursor_execute", self._hook)
        self.listener_removed.set()

    def _remove_when_finished(self, unfinished: list[Any]) -> None:
        for request in unfinished:
            request.done.wait()  # a daemon thread: it never keeps the process alive, and ends with the worker
        self._remove_listener()

    def __exit__(self, exc_type: object, exc: BaseException | None, tb: object) -> None:
        # Release first, so a parked request is never left stuck. Then establish that every tracked worker has finished:
        # a listener removed from under an active worker is a silent detach. If completion cannot be established inside
        # the bounded wait, the listener is **retained** (a daemon thread removes it when the workers do) and the
        # failure is explicit: an `AssertionError` when nothing else is propagating, a note on the exception that is
        # (which is never replaced). A failed removal never masks the exception that is already propagating.
        self.resume.set()
        deadline = time.monotonic() + self.cleanup_seconds
        unfinished: list[Any] = []
        for request in self._tracked:
            if not request.done.wait(max(0.0, deadline - time.monotonic())):
                unfinished.append(request)
        if not unfinished:
            self._remove_listener()
            return
        self.listener_retained = True
        threading.Thread(
            target=self._remove_when_finished,
            args=(unfinished,),
            daemon=True,
            name="gate-listener-removal",
        ).start()
        message = (
            f"the gate's listener was RETAINED: {len(unfinished)} worker(s) had not finished after the bounded "
            f"cleanup wait of {self.cleanup_seconds}s ({'; '.join(r.describe() for r in unfinished)}); it is removed "
            f"when they finish. {self.describe()}"
        )
        if exc is not None:
            exc.add_note(message)
            return
        raise AssertionError(message)

    def wait_reached(self) -> None:
        # The deadline report is taken here, inside the `with`, before this assertion is raised: the parked requests,
        # the listener and the pool are all still alive (no teardown has run). The gate must be REACHED by
        # `armed_at + WAIT_SECONDS`; the verdict uses the published arrival's own time, not when this thread wakes
        # (`await_arrival`).
        deadline = self.armed_at + WAIT_SECONDS
        on_time, arrived_at, observed_at = await_arrival(self.arrival, deadline)
        arrival = (
            f"reached LATE, +{arrived_at - self.armed_at:.2f}s after arming"
            if arrived_at is not None
            else "not reached"
        )
        assert on_time, (
            "the request never reached the gated statement by its deadline; "
            f"{arrival} (deadline +{WAIT_SECONDS:.2f}s, observed at +{observed_at - self.armed_at:.2f}s; "
            f"last settle before a race test: {last_settle()}); {self.describe()}\n"
            f"{activity_report(self.engine)}"
            f"{diagnostics.deadline_message('gate never reached: ' + self.describe(), engine=self.engine)}"
        )

    def release(self) -> None:
        self.resume.set()


def sessions_blocked_by(engine: Engine, holder_pid: int) -> int:
    """How many sessions wait, directly or along the queue of waiters, on `holder_pid`."""
    with engine.connect() as connection:
        return int(
            connection.execute(
                text("""
                    WITH RECURSIVE chain(pid, blocker) AS (
                        SELECT a.pid, b.blocker
                        FROM pg_stat_activity a, unnest(pg_blocking_pids(a.pid)) AS b(blocker)
                        WHERE a.datname = current_database() AND a.wait_event_type = 'Lock'
                      UNION
                        SELECT chain.pid, b.blocker
                        FROM chain, unnest(pg_blocking_pids(chain.blocker)) AS b(blocker)
                    )
                    SELECT count(DISTINCT pid) FROM chain WHERE blocker = :holder
                """),
                {"holder": holder_pid},
            ).scalar_one()
        )


def wait_until_blocked(engine: Engine, gate: StatementGate, *, expected: int = 1) -> None:
    """Waits until `expected` sessions are blocked by the gated request's session."""
    assert gate.pid is not None
    deadline = time.monotonic() + WAIT_SECONDS
    while time.monotonic() < deadline:
        if sessions_blocked_by(engine, gate.pid) >= expected:
            return
        assert not gate.expired, (
            f"the gate released by timeout while the block was being established: {gate.describe()}"
        )
        time.sleep(0.02)
    raise AssertionError(
        f"expected {expected} session(s) blocked by pid {gate.pid}; "
        f"{sessions_blocked_by(engine, gate.pid)} were; {gate.describe()}\n{activity_report(engine)}"
        f"{diagnostics.deadline_message('sessions never blocked: ' + gate.describe(), engine=engine)}"
    )


def run_in_thread(name: str, operation: Callable[[], Any]) -> "Request":
    """Runs `operation` (an HTTP call) on its own named thread and returns a handle to its result."""
    request = Request(name)

    def run() -> None:
        try:
            request.result = operation()
        except BaseException as exc:  # noqa: BLE001 - surfaced to the test
            request.error = exc
        finally:
            request.ended = time.monotonic()
            request.done.set()

    request.thread = threading.Thread(target=run, name=name, daemon=True)
    request.thread.start()
    request.thread_ident = request.thread.ident
    return request


class Request:
    def describe(self) -> str:
        """The request's outcome so far, for a failed wait's message."""
        if not self.done.is_set():
            return f"{self.name}: still running after {time.monotonic() - self.started:.2f}s"
        took = (self.ended or time.monotonic()) - self.started
        if self.error is not None:
            return f"{self.name}: raised {self.error!r} after {took:.2f}s"
        status = getattr(self.result, "status_code", None)
        text_ = str(getattr(self.result, "text", self.result))[:200]
        return f"{self.name}: finished {status} {text_!r} after {took:.2f}s"

    def __init__(self, name: str) -> None:
        self.started = time.monotonic()
        self.ended: float | None = None
        self.name = name
        self.result: Any = None
        self.error: BaseException | None = None
        self.done = threading.Event()
        self.thread = threading.Thread()
        self.thread_ident: int | None = None
        diagnostics.LIVE_REQUESTS.add(self)

    def wait(self, why: str) -> Any:
        assert self.done.wait(WAIT_SECONDS), (
            f"{self.name} did not finish: {why}"
            f"{diagnostics.deadline_message(f'{self.name} did not finish: {why}')}"
        )
        assert self.error is None, f"{self.name} raised {self.error!r}"
        return self.result

    def finished(self) -> bool:
        return self.done.is_set()


def new_key() -> str:
    return f"race-{uuid.uuid4().hex[:12]}"


def wait_until_pid_blocks(engine: Engine, holder_pid: int, *, expected: int = 1) -> None:
    """Waits until `expected` sessions are blocked by `holder_pid` (a session the test holds open
    itself, e.g. the fixture helper's transaction, rather than a gated request)."""
    deadline = time.monotonic() + WAIT_SECONDS
    while time.monotonic() < deadline:
        if sessions_blocked_by(engine, holder_pid) >= expected:
            return
        time.sleep(0.02)
    raise AssertionError(
        f"expected {expected} session(s) blocked by pid {holder_pid}; "
        f"{sessions_blocked_by(engine, holder_pid)} were\n{activity_report(engine)}"
        f"{diagnostics.deadline_message(f'sessions never blocked by pid {holder_pid}', engine=engine)}"
    )


def deadlock_count(engine: Engine) -> int:
    """The database's cumulative deadlock counter: a 40P01 abort increments it, so a 5xx loser can
    be told apart from an arbitrary error."""
    with engine.connect() as connection:
        return int(
            connection.execute(
                text("SELECT deadlocks FROM pg_stat_database WHERE datname = current_database()")
            ).scalar_one()
        )


def wait_for_deadlock_count(engine: Engine, at_least: int) -> int:
    """Polls (the statistics are flushed asynchronously) until the counter reaches `at_least`."""
    deadline = time.monotonic() + WAIT_SECONDS
    count = deadlock_count(engine)
    while count < at_least and time.monotonic() < deadline:
        time.sleep(0.1)
        count = deadlock_count(engine)
    return count
