"""A gate's arrival deadline (P15-C11 E4 harness correction, after the independent review in S01 plan section 12.5).

The verdict is decided by when the gate was *reached*, recorded together with its signal (`Arrival`), never by when the
waiting thread happens to wake, and no time is credited for garbage collection. These cases reproduce the review's
findings against the earlier pause-credit wait and pin the corrected semantics:

* a gate first reached after its deadline fails, also with no garbage collection at all (finding 1);
* a gate reached before its deadline passes, also when the waiting thread wakes late;
* boundaries: an arrival exactly at the deadline is on time, one later is not; there is no second (ceiling) bound;
* the arrival's time and its signal are one observation (finding 2): an observer never sees one without the other;
* a collection that lets other threads run, crossing the wait's entry or its deadline, earns no credit (finding 3);
* entering a gate settles accumulated garbage before arming and keeps the caller's automatic-collection setting;
* the controlled-collection helper restores the prior GC setting and ends its collector on every exit path (finding 4).
"""

import contextlib
import gc
import sys
import threading
import time
import weakref
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import create_engine

from tests import deadline_diagnostics as diagnostics
from tests import http_race_support as harness
from tests.http_race_support import Arrival, StatementGate, await_arrival

pytestmark = pytest.mark.unit


# -- controlled scheduling --------------------------------------------------------------------------------------------


@contextlib.contextmanager
def gil_kept_by_running_threads() -> Iterator[None]:
    """A running Python thread keeps the GIL until it blocks or ends (the switch interval is far longer than any case),
    so a thread that spins makes every other thread wait for it: a waiter whose timeout expired cannot look yet."""
    before = sys.getswitchinterval()
    sys.setswitchinterval(5.0)
    try:
        yield
    finally:
        sys.setswitchinterval(before)


def spin_until(instant: float) -> None:
    while time.monotonic() < instant:
        pass


class _Held:
    """A cyclic object whose finalizer blocks (releasing the GIL) until released: a collection that lasts as long as the
    test decides and during which other threads run."""

    def __init__(self, entered: threading.Event, release: threading.Event) -> None:
        self.me = self
        self.entered = entered
        self.release = release

    def __del__(self) -> None:
        self.entered.set()
        self.release.wait(30)


@contextlib.contextmanager
def held_collection() -> Iterator[threading.Event]:
    """Starts a full collection on a `collector` thread and yields once it is inside the held finalizer; on EVERY exit
    path the finalizer is released, the collector joined and the caller's automatic-collection setting restored."""
    was_enabled = gc.isenabled()
    entered, release = threading.Event(), threading.Event()
    collector: threading.Thread | None = None
    gc.disable()  # the cycle must wait for the explicit collection
    try:
        _Held(entered, release)
        collector = threading.Thread(target=gc.collect, name="collector", daemon=True)
        collector.start()
        assert entered.wait(10), "the collection never reached the held finalizer"
        assert diagnostics.gc_in_progress_since() is not None
        yield release
    finally:
        release.set()
        if collector is not None:
            collector.join(10)
            assert not collector.is_alive(), "the collector thread did not end"
        if was_enabled:
            gc.enable()


def dummy_engine() -> Any:
    """An engine that is never connected (listeners only); a report's database section then fails and says so."""
    return create_engine("postgresql+psycopg://nobody:nothing@127.0.0.1:9/none")


# -- finding 1: late arrival ------------------------------------------------------------------------------------------


def test_a_gate_first_reached_after_its_deadline_fails_although_the_waiter_then_sees_it_set() -> (
    None
):
    arrival = Arrival()
    completed = diagnostics.gc_completed_seconds()
    with gil_kept_by_running_threads():
        deadline = time.monotonic() + 0.05

        def late() -> None:
            spin_until(deadline + 0.05)  # keeps the GIL past the deadline
            arrival.mark()

        thread = threading.Thread(target=late)
        thread.start()
        on_time, arrived_at, observed_at = await_arrival(arrival, deadline)
        thread.join()
    assert arrival.event.is_set()  # what the earlier wait sampled after waking, and accepted
    assert arrived_at is not None and arrived_at > deadline
    assert on_time is False
    assert diagnostics.gc_completed_seconds() - completed < 0.01  # no collection was involved


def test_a_gate_reached_before_its_deadline_passes_although_the_waiter_looks_late() -> None:
    arrival = Arrival()
    with gil_kept_by_running_threads():
        deadline = time.monotonic() + 0.1

        def early_then_busy() -> None:
            spin_until(deadline - 0.05)
            arrival.mark()
            spin_until(deadline + 0.1)  # the waiter cannot look until after the deadline

        thread = threading.Thread(target=early_then_busy)
        thread.start()
        on_time, arrived_at, observed_at = await_arrival(arrival, deadline)
        thread.join()
    assert arrived_at is not None and arrived_at <= deadline < observed_at
    assert on_time is True


@pytest.mark.parametrize(
    ("offset", "on_time"), [(-1e-6, True), (0.0, True), (1e-6, False), (5.0, False)]
)
def test_the_boundary_is_the_arrival_deadline_itself_and_there_is_no_second_bound(
    offset: float, on_time: bool
) -> None:
    deadline = time.monotonic() + 1.0
    arrival = Arrival(clock=lambda: deadline + offset)
    arrival.mark()
    verdict, arrived_at, _observed = await_arrival(arrival, deadline)
    assert (verdict, arrived_at) == (on_time, deadline + offset)


def test_a_gate_never_reached_fails_at_its_deadline() -> None:
    started = time.monotonic()
    on_time, arrived_at, observed_at = await_arrival(Arrival(), started + 0.1)
    assert (on_time, arrived_at) == (False, None)
    assert 0.1 <= observed_at - started < 2.0


# -- finding 2: one observation ---------------------------------------------------------------------------------------


def test_the_arrival_time_and_its_signal_are_one_observation() -> None:
    """The marker is inside `mark` (it has read its clock and not yet signalled) when the deadline passes. The observer
    waits for the mark to finish and judges by the recorded time; it never decides on 'not yet signalled'."""
    in_clock, go = threading.Event(), threading.Event()
    when: dict[str, float] = {}

    def slow_clock() -> float:
        in_clock.set()
        go.wait(10)
        return when["t"]

    arrival = Arrival(clock=slow_clock)
    marker = threading.Thread(target=arrival.mark)
    marker.start()
    assert in_clock.wait(10)
    deadline = time.monotonic() + 0.02
    when["t"] = deadline - 0.01  # the arrival happened before the deadline
    timer = threading.Timer(0.2, go.set)  # the mark completes well after the deadline
    timer.start()
    on_time, arrived_at, observed_at = await_arrival(arrival, deadline)
    marker.join(10)
    timer.join(10)
    assert observed_at > deadline
    assert (on_time, arrived_at) == (True, deadline - 0.01)


def test_completed_collection_time_never_goes_backwards_and_a_running_one_is_reported_apart() -> (
    None
):
    readings = [diagnostics.gc_completed_seconds()]
    with held_collection():
        readings.append(
            diagnostics.gc_completed_seconds()
        )  # read while the collection runs (this thread can run)
        in_progress = diagnostics.gc_in_progress_since()
        time.sleep(0.05)
        readings.append(diagnostics.gc_completed_seconds())
    readings.append(diagnostics.gc_completed_seconds())
    assert in_progress is not None
    assert readings == sorted(readings)  # monotonic
    assert readings[1] == readings[0] == readings[2]  # nothing in progress is counted
    assert readings[3] >= readings[2] + 0.05  # the completed interval, once its stop callback ran
    assert diagnostics.gc_in_progress_since() is None


# -- finding 3: no credit for a collection during which other threads ran ----------------------------------------------


def test_a_collection_crossing_the_wait_entry_earns_no_credit() -> None:
    """The collection began before the wait and is still active at the verdict; the arrival came after the deadline,
    and the observer judges it only then (the late thread keeps the GIL until it has marked, then blocks)."""
    arrival = Arrival()
    parked = threading.Event()
    with held_collection(), gil_kept_by_running_threads():
        deadline = time.monotonic() + 0.05

        def late() -> None:
            spin_until(deadline + 0.05)
            arrival.mark()
            parked.wait(10)  # blocks (yielding the GIL) while the collection is still active

        thread = threading.Thread(target=late)
        thread.start()
        on_time, arrived_at, _observed = await_arrival(arrival, deadline)
        in_progress = diagnostics.gc_in_progress_since()
        parked.set()
        thread.join(10)
    assert in_progress is not None  # still collecting at the verdict
    assert arrived_at is not None and arrived_at > deadline  # judged after the late mark
    assert on_time is False  # the earlier wait credited the whole collection and passed


def test_an_arrival_during_a_collection_before_the_deadline_is_on_time() -> None:
    arrival = Arrival()
    deadline = time.monotonic() + 5.0
    with held_collection():
        arrival.mark()  # this thread runs during the collection
        on_time, arrived_at, _observed = await_arrival(arrival, deadline)
    assert on_time is True and arrived_at is not None and arrived_at <= deadline


def test_a_collection_crossing_the_deadline_earns_no_credit() -> None:
    arrival = Arrival()
    deadline = time.monotonic() + 0.1
    collecting = threading.Event()
    done = threading.Event()

    def collect_across_the_deadline() -> None:
        with held_collection() as release:
            collecting.set()
            spin_until(deadline + 0.1)
            arrival.mark()  # reached during the collection, after the deadline
            release.set()
        done.set()

    worker = threading.Thread(target=collect_across_the_deadline)
    worker.start()
    on_time, _arrived_at, _observed = await_arrival(arrival, deadline)
    worker.join(10)
    assert collecting.is_set() and done.is_set()
    assert on_time is False


# -- settling before a race test; the gate judged by its arrival --------------------------------------------------------


class _Marker:
    def __init__(self) -> None:
        self.me = self  # a cycle: only a collection frees it


class _Item:
    def __init__(self, module: Any, nodeid: str = "fake::test") -> None:
        self.module = module
        self.nodeid = nodeid


def test_this_race_test_was_settled_by_the_setup_hook_before_its_fixtures(
    request: pytest.FixtureRequest,
) -> None:
    """The wiring: tests/conftest.py's `tryfirst` setup hook settled for this very test (its module uses the harness)."""
    settled = harness.last_settle()
    assert settled is not None and settled[0] == request.node.nodeid


@pytest.mark.parametrize("enabled", [False, True])
def test_settling_collects_accumulated_garbage_and_keeps_the_gc_setting(enabled: bool) -> None:
    was = gc.isenabled()
    collected = threading.Event()
    gc.disable()  # accumulate the debt without an automatic collection
    try:
        marker = _Marker()
        weakref.finalize(marker, collected.set)
        del marker
        assert not collected.is_set()
        (gc.enable if enabled else gc.disable)()
        took = harness.settle_before_race_test(_Item(sys.modules[__name__], "this::settle"))
        assert collected.is_set() and took is not None
        assert harness.last_settle() is not None and harness.last_settle()[0] == "this::settle"  # type: ignore[index]
        assert gc.isenabled() is enabled
    finally:
        (gc.enable if was else gc.disable)()


def test_a_settle_freezes_its_survivors_and_a_periodic_full_settle_reclaims_frozen_cycles(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Survivors are frozen (later collections skip them); a cycle that becomes garbage while frozen is reclaimed only by
    the next full settle, which unfreezes first."""
    monkeypatch.setattr(harness, "FULL_SETTLE_EVERY", 2)
    monkeypatch.setattr(harness, "_SETTLES", [0])
    item = _Item(sys.modules[__name__], "this::freeze")
    collected = threading.Event()
    keep = [_Marker()]
    weakref.finalize(keep[0], collected.set)
    harness.settle_before_race_test(item)  # 1st: full, then the marker (alive) is frozen
    assert harness.last_settle()[3] is True and gc.get_freeze_count() > 0  # type: ignore[index]
    keep.clear()  # the marker's cycle is now garbage, but frozen
    harness.settle_before_race_test(item)  # 2nd: not full, frozen objects are skipped
    assert harness.last_settle()[3] is False and not collected.is_set()  # type: ignore[index]
    harness.settle_before_race_test(item)  # 3rd: full, unfreezes first
    assert harness.last_settle()[3] is True and collected.is_set()  # type: ignore[index]


def test_only_modules_that_use_the_harness_are_settled() -> None:
    import types

    plain = types.ModuleType("tests.fake_plain")
    plain.helper = len  # type: ignore[attr-defined]
    direct = types.ModuleType("tests.fake_direct")
    direct.Gate = StatementGate  # type: ignore[attr-defined]
    via = types.ModuleType("tests.fake_via")
    via.helper = type("Helper", (), {"__module__": "tests.fake_direct"})  # type: ignore[attr-defined]
    sys.modules["tests.fake_direct"] = direct
    try:
        assert harness.uses_race_harness(plain) is False
        assert harness.uses_race_harness(direct) is True
        assert harness.uses_race_harness(via) is True  # through another test module that uses it
        assert (
            harness.settle_before_race_test(_Item(plain)) is None
        )  # nothing collected for a plain module
    finally:
        del sys.modules["tests.fake_direct"]


def test_a_gate_reached_on_time_passes_although_a_collection_crosses_its_wait(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(harness, "WAIT_SECONDS", 0.05)
    engine = dummy_engine()
    # The collection is already active (inside its held finalizer) before the gate is entered: starting one traverses
    # the whole heap first, which in a large test process takes longer than this deadline. It then spans the gate's
    # entry, arming, arrival and deadline.
    with held_collection(), StatementGate(engine, r"^NEVER$") as gate:
        gate._signal_reached()  # reached during the collection, before the deadline
        spin_until(gate.armed_at + 0.1)  # the collection continues past the deadline
        assert diagnostics.gc_in_progress_since() is not None
        gate.wait_reached()
        gate.release()
    engine.dispose()


def test_a_gate_reached_after_its_deadline_fails_with_a_late_verdict(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("RUNNER_DEADLINE_DIAG_DIR", str(tmp_path))
    monkeypatch.setattr(harness, "WAIT_SECONDS", 0.05)
    # the never-connected engine has no database to report on: skip those two collectors (they are tested with a real
    # database in tests/database/test_deadline_diagnostics.py), keep the rest of the report
    monkeypatch.setattr(
        harness, "activity_report", lambda _engine: "[no database in this unit test]"
    )
    monkeypatch.setattr(
        diagnostics, "_database_section", lambda _engines: "[no database in this unit test]"
    )
    engine = dummy_engine()
    with StatementGate(engine, r"^NEVER$") as gate:
        late = threading.Thread(
            target=lambda: (spin_until(gate.armed_at + 0.1), gate._signal_reached())
        )
        late.start()
        with pytest.raises(AssertionError) as raised:
            gate.wait_reached()
        late.join(10)
        gate.release()
    engine.dispose()
    message = str(raised.value)
    assert "the request never reached the gated statement by its deadline" in message
    assert "reached LATE" in message or "not reached" in message


def test_an_event_set_without_its_arrival_time_is_never_on_time() -> None:
    """A subclass must signal through `_signal_reached`; setting `reached` directly gives no arrival time and fails."""
    arrival = Arrival()
    arrival.event.set()
    on_time, arrived_at, _observed = await_arrival(arrival, time.monotonic() + 1.0)
    assert (on_time, arrived_at) == (False, None)


# -- finding 4: the helper restores state and ends its thread on every path ---------------------------------------------


@pytest.mark.parametrize("enabled", [False, True])
def test_the_collection_helper_restores_the_gc_setting(enabled: bool) -> None:
    was = gc.isenabled()
    (gc.enable if enabled else gc.disable)()
    try:
        with held_collection():
            pass
        assert gc.isenabled() is enabled
    finally:
        (gc.enable if was else gc.disable)()


def test_the_collection_helper_ends_its_collector_and_restores_state_when_the_body_raises() -> None:
    was = gc.isenabled()
    gc.disable()
    try:
        with pytest.raises(RuntimeError, match="the wait failed"), held_collection():
            raise RuntimeError("the wait failed")
        assert not [t for t in threading.enumerate() if t.name == "collector" and t.is_alive()]
        assert gc.isenabled() is False
    finally:
        (gc.enable if was else gc.disable)()
