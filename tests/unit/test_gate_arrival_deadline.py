"""A gate's arrival deadline (P15-C11 E4 harness correction, after the independent reviews in S01 plan sections 12.5,
12.7 and 12.9).

The verdict is decided by when the gate was *reached* (`Arrival`: published by an atomic claim, timed by a clock reading
taken after it), never by when the waiting thread happens to wake, and no time is credited for garbage collection.
These cases pin the semantics:

* a gate first reached after its deadline fails, also with no garbage collection at all (12.5 finding 1);
* a gate reached before its deadline passes, also when the waiting thread wakes late;
* boundaries: an arrival exactly at the deadline is on time, one later is not; there is no second (ceiling) bound;
* publication (12.7, 12.9): nothing is signalled before the claim; an interruption before it leaves nothing and a retry
  publishes, one after it keeps the publication and a retry completes it; competing markers record one time;
* one judgement per deadline (12.9): whatever the marker's stall (in the public signal, after it, after an early clock
  sample, on entry, inside a notification), every look at one deadline agrees, a waiter that timed out is not passed by
  a later publication, and no look is held by the marker;
* a collection that lets other threads run, crossing the wait's entry or its deadline, earns no credit (finding 3);
* settling before a race test collects accumulated garbage, before the test's fixtures, and leaves the caller's
  collection state, its frozen objects and live asyncio tasks alone (12.7);
* recording sessions (12.9): sequential sessions end their recording and keep the caller's state; a nested session
  leaves its outer session's hooks; a session ending mid-dispatch leaves the worker intact; a retained worker stays
  out of a later session's report;
* the controlled-collection helper restores the prior GC setting and leaves no work behind on every exit path,
  including a collector that cannot start (finding 4, 12.7).
"""

import asyncio
import contextlib
import gc
import json
import os
import re
import subprocess
import sys
import threading
import time
import weakref
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import create_engine

from tests import deadline_diagnostics as diagnostics
from tests import http_race_support as harness
from tests.http_race_support import Arrival, StatementGate, await_arrival

pytestmark = pytest.mark.unit

REPO_ROOT = Path(__file__).resolve().parents[2]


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
        self.me: _Held | None = self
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
    started: threading.Thread | None = None
    gc.disable()  # the cycle must wait for the explicit collection
    try:
        held = _Held(entered, release)
        unreferenced = weakref.ref(held)
        del held  # only the cycle keeps it alive now: the collection finds it
        collector = threading.Thread(target=gc.collect, name="collector", daemon=True)
        try:
            collector.start()
        except BaseException:
            # The collector never ran: break the cycle so no held finalizer waits for a later collection. The original
            # exception propagates unchanged; `release` is set first, so the finalizer returns at once if it runs here.
            release.set()
            leftover = unreferenced()
            if leftover is not None:
                leftover.me = None
            del leftover
            raise
        started = collector
        assert entered.wait(10), "the collection never reached the held finalizer"
        assert diagnostics.gc_in_progress_since() is not None
        yield release
    finally:
        release.set()
        try:
            if started is not None:  # only a started thread can be joined
                started.join(10)
                assert not started.is_alive(), "the collector thread did not end"
        finally:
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


def test_an_event_set_without_a_published_arrival_is_never_on_time() -> None:
    """A subclass must signal through `_signal_reached`; setting `reached` directly publishes nothing and fails."""
    arrival = Arrival()
    arrival.event.set()
    on_time, arrived_at, _observed = await_arrival(arrival, time.monotonic() + 0.1)
    assert (on_time, arrived_at) == (False, None)


# -- publication (12.7, 12.9): one commit point, nothing signalled before it ---------------------------------------------


class _Interrupted(BaseException):
    """Stands for an asynchronous interruption (KeyboardInterrupt, a cancellation) inside the marker."""


def _interrupt_on_entry_once() -> Callable[[Any, str, Any], None]:
    """A trace function that interrupts the traced thread on its first entry into `Arrival.mark`: before anything in it
    has run."""
    fired: list[int] = []

    def tracer(frame: Any, event_: str, _arg: Any) -> None:
        if event_ == "call" and frame.f_code is Arrival.mark.__code__ and not fired:
            fired.append(1)
            raise _Interrupted

    return tracer


def test_an_interruption_before_publication_leaves_nothing_and_a_retry_publishes() -> None:
    arrival = Arrival()
    deadline = time.monotonic() + 0.1
    sys.settrace(_interrupt_on_entry_once())
    try:
        with pytest.raises(_Interrupted):
            arrival.mark()
    finally:
        sys.settrace(None)
    assert not arrival.committed() and arrival.at() is None and not arrival.event.is_set()
    assert await_arrival(arrival, deadline)[:2] == (False, None)
    published = arrival.mark()  # the retry is not poisoned
    assert arrival.committed() and arrival.at() == published and arrival.event.is_set()
    assert await_arrival(arrival, published + 1.0)[:2] == (True, published)


@pytest.mark.parametrize("where", ["in-the-clock", "at-the-signal", "after-the-signal"])
def test_an_interruption_after_publication_keeps_it_and_a_retry_completes_it(where: str) -> None:
    """Interrupted after the commit point: the publication stands (it cannot be withdrawn: an observer may already have
    judged it). Its time is the first reading taken after it, by an observer if the marker did not record one, and a
    retry completes the notification and returns that one time. A signal is never left standing without a publication."""
    calls: list[int] = []

    def clock() -> float:
        calls.append(1)
        if where == "in-the-clock" and len(calls) == 1:
            raise _Interrupted
        return time.monotonic()

    arrival = Arrival(clock=clock)
    if where != "in-the-clock":
        real_set = arrival.event.set

        def interrupted_set() -> None:
            if not getattr(interrupted_set, "fired", False):
                interrupted_set.fired = True  # type: ignore[attr-defined]
                if where == "after-the-signal":
                    real_set()
                raise _Interrupted
            real_set()

        arrival.event.set = interrupted_set  # type: ignore[method-assign]
    deadline = time.monotonic() + 1.0
    with pytest.raises(_Interrupted):
        arrival.mark()
    assert arrival.committed()
    assert arrival.event.is_set() == (where == "after-the-signal")
    on_time, arrived_at, _observed = await_arrival(arrival, deadline)  # records a time if none was
    assert on_time is True and arrived_at is not None and arrived_at <= deadline
    assert arrival.mark() == arrived_at and arrival.event.is_set()
    assert await_arrival(arrival, deadline)[:2] == (True, arrived_at)


def test_a_second_marker_never_waits_for_a_stalled_first() -> None:
    """The first marker has published and stalls in its clock: a second mark returns at once with the one recorded
    time (its own reading, taken after it found the publication), and so does the first when it resumes."""
    release, parked = threading.Event(), threading.Event()
    arrival = Arrival(clock=_clock_parked_after_sampling(release, parked))
    first: list[float] = []
    marker = threading.Thread(target=lambda: first.append(arrival.mark()), name="marker")
    failsafe = threading.Timer(5.0, release.set)  # only if the second marker waits for the first
    failsafe.start()
    try:
        marker.start()
        assert parked.wait(10)
        started = time.monotonic()
        second = arrival.mark()
        waited = time.monotonic() - started
        stalled_throughout = not release.is_set()
    finally:
        release.set()
        failsafe.cancel()
        marker.join(10)
    assert stalled_throughout and waited < 1.0
    assert first == [second] and arrival.at() == second


# -- one judgement per deadline (12.9): Luna's schedules ----------------------------------------------------------------
#
# Each schedule stalls a marker somewhere between being called and having published, across the deadline, and then
# judges the same arrival against the same deadline more than once. Whatever the stall, every observation of one
# deadline must agree, and an observer must never be held by the stalled marker.


def _marker(arrival: Arrival, *, park_on_entry: threading.Event | None = None) -> threading.Thread:
    """A `marker` thread that calls `arrival.mark()`; with `park_on_entry` (an event the test sets to release it), it
    parks on entering `mark` — marking has begun, nothing is done yet."""
    parked = threading.Event()

    def run() -> None:
        if park_on_entry is not None:

            def tracer(frame: Any, event_: str, _arg: Any) -> None:
                if event_ == "call" and frame.f_code is Arrival.mark.__code__:
                    parked.set()
                    park_on_entry.wait(10)

            sys.settrace(tracer)
        try:
            arrival.mark()
        finally:
            sys.settrace(None)

    thread = threading.Thread(target=run, name="marker", daemon=True)
    thread.parked = parked  # type: ignore[attr-defined]
    return thread


def _clock_parked_after_sampling(
    release: threading.Event, parked: threading.Event
) -> Callable[[], float]:
    """A clock whose first read on the `marker` thread samples the time and then parks until `release`: an early sample
    that is returned late. Every other read is the plain clock."""
    used: list[float] = []

    def clock() -> float:
        now = time.monotonic()
        if threading.current_thread().name == "marker" and not used:
            used.append(now)
            parked.set()
            release.wait(10)
        return now

    return clock


def _same_judgement(
    a: tuple[bool, float | None, float], b: tuple[bool, float | None, float]
) -> bool:
    """Two observations of one deadline agree: the same verdict and, when on time, the same accepted time. (An arrival
    absent at one look and recorded late by the next is the same failure.)"""
    return a[0] == b[0] and (not a[0] or a[1] == b[1])


def test_a_marker_held_in_the_public_signal_is_judged_the_same_by_every_observer() -> None:
    """Luna 12.9 schedule 1: the public event's condition lock is held while the marker publishes. An observer at the
    deadline and a later observer of the same deadline must agree."""
    arrival = Arrival()
    deadline = time.monotonic() + 0.06
    marker = _marker(arrival)
    arrival.event._cond.acquire()  # type: ignore[attr-defined]
    try:
        marker.start()
        first = await_arrival(arrival, deadline)
    finally:
        arrival.event._cond.release()  # type: ignore[attr-defined]
    marker.join(10)
    second = await_arrival(arrival, deadline)
    assert first[2] - deadline < 1.0  # the observer was not held by the marker
    assert _same_judgement(first, second)


def test_a_marker_parked_after_its_public_signal_is_judged_the_same_by_every_observer() -> None:
    """Luna 12.9 schedule 2: the marker parks just after setting the public signal, across the deadline."""
    arrival = Arrival()
    real_set = arrival.event.set
    parked, release = threading.Event(), threading.Event()

    def set_then_park() -> None:
        real_set()
        parked.set()
        release.wait(10)

    arrival.event.set = set_then_park  # type: ignore[method-assign]
    deadline = time.monotonic() + 0.06
    marker = _marker(arrival)
    try:
        marker.start()
        first = await_arrival(arrival, deadline)
    finally:
        release.set()
    marker.join(10)
    second = await_arrival(arrival, deadline)
    assert parked.is_set()
    assert first[2] - deadline < 1.0
    assert _same_judgement(first, second)


@pytest.mark.parametrize("park", ["after-clock-sample", "on-entry"])
def test_marking_begun_before_the_deadline_is_judged_once(park: str) -> None:
    """An early clock sample whose publication completes after the deadline (Luna 12.9), and a mark that parks on
    entry: the observer at the deadline and every later observer of that deadline agree. A mark parked on entry has
    published nothing by the deadline and fails."""
    release, parked = threading.Event(), threading.Event()
    if park == "on-entry":
        arrival = Arrival()
        marker = _marker(arrival, park_on_entry=release)
        parked = marker.parked  # type: ignore[attr-defined]
    else:
        arrival = Arrival(clock=_clock_parked_after_sampling(release, parked))
        marker = _marker(arrival)
    deadline = time.monotonic() + 0.06
    try:
        marker.start()
        assert parked.wait(10)
        first = await_arrival(arrival, deadline)
    finally:
        release.set()
    marker.join(10)
    second = await_arrival(arrival, deadline)
    assert first[2] - deadline < 1.0
    assert _same_judgement(first, second)
    if park == "on-entry":
        assert first[0] is False


def test_a_timely_claim_whose_time_is_first_recorded_after_the_deadline_fails_conservatively() -> (
    None
):
    """The documented one-sided guarantee (Luna 12.11): the marker claims before the deadline, then stalls before storing
    its reading; the first look comes after the deadline and records its own (later) time. The verdict is a failure,
    and the marker's earlier reading, offered after that, does not change it for any look."""
    release, parked = threading.Event(), threading.Event()
    arrival = Arrival(clock=_clock_parked_after_sampling(release, parked))
    marker = _marker(arrival)
    deadline = time.monotonic() + 0.05
    try:
        marker.start()
        assert parked.wait(10)  # claimed (before the deadline), reading taken, not stored
        assert arrival.committed() and arrival.at() is None
        spin_until(deadline + 0.01)
        first = await_arrival(arrival, deadline)
    finally:
        release.set()
    marker.join(10)
    later = await_arrival(arrival, deadline)
    assert first[0] is False and first[1] is not None and first[1] > deadline
    assert later[:2] == first[:2]


@pytest.mark.parametrize("park", ["after-clock-sample", "on-entry"])
def test_a_waiter_that_timed_out_is_not_passed_by_a_publication_after_its_timeout(
    park: str,
) -> None:
    """Luna 12.9 schedule 3: the waiter's wait has expired and, before its final read, a parked marker publishes. The
    waiter, an independent observer at the deadline and a later observer of the same deadline agree."""
    release, parked = threading.Event(), threading.Event()
    if park == "on-entry":
        arrival = Arrival()
        marker = _marker(arrival, park_on_entry=release)
    else:
        arrival = Arrival(clock=_clock_parked_after_sampling(release, parked))
        marker = _marker(arrival)
    deadline = time.monotonic() + 0.08
    at_the_deadline: list[tuple[bool, float | None, float]] = []
    real_wait = arrival.wait_published

    def wait_then_publish(timeout: float) -> bool:
        result = real_wait(timeout)
        if not at_the_deadline and time.monotonic() >= deadline:
            at_the_deadline.append(await_arrival(arrival, deadline))  # before the publication
            release.set()
            marker.join(10)  # the publication lands between the timeout and the waiter's final read
        return result

    arrival.wait_published = wait_then_publish  # type: ignore[method-assign]
    try:
        marker.start()
        waiter = await_arrival(arrival, deadline)
    finally:
        release.set()
    marker.join(10)
    later = await_arrival(arrival, deadline)
    assert _same_judgement(waiter, later)
    if at_the_deadline:
        assert at_the_deadline[0][0] == waiter[0]
    if park == "on-entry":
        assert waiter[0] is False


def test_a_look_reads_the_clock_before_it_checks_for_a_publication() -> None:
    """A look begins before the deadline; between its clock reading and its check, a marker publishes (before the
    deadline) and the deadline then passes. The look must not fail what is on time: the waiter's verdict and a later
    look's agree (both pass). A look that checked first and read the clock after would fail it."""
    release = threading.Event()
    arrival = Arrival()
    marker = _marker(arrival, park_on_entry=release)
    deadline = time.monotonic() + 0.3
    real_wait, real_record = arrival.wait_published, arrival.record
    published_inside_a_look: list[float | None] = []

    def short_wait(timeout: float) -> bool:  # wakes the waiter shortly before the deadline
        return real_wait(max(0.0, min(timeout, deadline - 0.05 - time.monotonic())))

    def record_with_a_publication_inside() -> float | None:
        found = real_record()
        if found is None and not published_inside_a_look and deadline - time.monotonic() < 0.1:
            release.set()
            marker.join(10)  # published now, before the deadline
            published_inside_a_look.append(arrival.at())
            spin_until(deadline + 0.01)  # and the deadline passes before the look ends
        return found

    arrival.wait_published = short_wait  # type: ignore[method-assign]
    arrival.record = record_with_a_publication_inside  # type: ignore[method-assign]
    try:
        marker.start()
        waiter = await_arrival(arrival, deadline)
    finally:
        release.set()
    marker.join(10)
    later = await_arrival(arrival, deadline)
    assert published_inside_a_look and published_inside_a_look[0] is not None
    assert published_inside_a_look[0] <= deadline
    assert _same_judgement(waiter, later) and waiter[0] is True


def test_an_observer_is_not_held_by_a_marker_stalled_inside_a_notification() -> None:
    """Luna 12.9: after publishing, a marker parks inside an event notification, holding that event's condition lock,
    while an observer is already waiting. The observer returns by its deadline (plus scheduling slack), not when the
    marker resumes."""
    arrival = Arrival()
    stalled, release = threading.Event(), threading.Event()
    for value in list(vars(arrival).values()):
        if isinstance(value, threading.Event):
            condition = value._cond  # type: ignore[attr-defined]

            def stalling_notify(
                *args: Any, _real: Any = condition.notify_all, **kwargs: Any
            ) -> None:
                if arrival.at() is None:  # only a notification made after publication stalls
                    _real(*args, **kwargs)
                    return
                stalled.set()
                release.wait(10)
                _real(*args, **kwargs)

            condition.notify_all = stalling_notify
    waiting = threading.Event()
    real_wait = arrival.wait_published

    def entered_wait(timeout: float) -> bool:
        waiting.set()
        return real_wait(timeout)

    arrival.wait_published = entered_wait  # type: ignore[method-assign]
    deadline = time.monotonic() + 0.12
    result: list[tuple[bool, float | None, float]] = []
    observer = threading.Thread(target=lambda: result.append(await_arrival(arrival, deadline)))
    marker = _marker(arrival)
    failsafe = threading.Timer(5.0, release.set)  # only if the observer is held by the marker
    failsafe.start()
    try:
        observer.start()
        assert waiting.wait(10)
        marker.start()
        observer.join(10)
    finally:
        release.set()
        failsafe.cancel()
        marker.join(10)
    assert stalled.is_set() and result
    on_time, arrived_at, observed_at = result[0]
    assert observed_at - deadline < 1.0, (
        f"observer held {observed_at - deadline:.2f}s past its deadline"
    )
    assert on_time is True and arrived_at is not None and arrived_at <= deadline


def test_a_competing_marker_is_not_held_by_a_first_marker_stalled_inside_the_public_signal() -> (
    None
):
    """Luna 12.11: the first marker is parked inside the public event's notification, holding its condition lock. A
    second mark finds the arrival published and signalled, and returns the one recorded time without waiting."""
    arrival = Arrival()
    condition = arrival.event._cond  # type: ignore[attr-defined]
    real_notify = condition.notify_all
    stalled, release = threading.Event(), threading.Event()

    def stalling_notify(*args: Any, **kwargs: Any) -> None:
        if threading.current_thread().name == "marker":
            stalled.set()
            release.wait(10)
        real_notify(*args, **kwargs)

    condition.notify_all = stalling_notify
    first: list[float] = []
    marker = threading.Thread(target=lambda: first.append(arrival.mark()), name="marker")
    failsafe = threading.Timer(5.0, release.set)  # only if the second marker waits for the first
    failsafe.start()
    try:
        marker.start()
        assert stalled.wait(10)
        started = time.monotonic()
        second = arrival.mark()
        waited = time.monotonic() - started
        held_throughout = not release.is_set()
    finally:
        release.set()
        failsafe.cancel()
        marker.join(10)
    assert held_throughout and waited < 1.0, f"the second marker waited {waited:.2f}s"
    assert first == [second] and arrival.at() == second


def test_competing_markers_publish_a_single_time() -> None:
    arrival = Arrival()
    barrier = threading.Barrier(8)
    results: list[float | None] = []

    def run() -> None:
        barrier.wait(10)
        results.append(arrival.mark())

    threads = [threading.Thread(target=run) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(10)
    assert len(results) == 8 and len(set(results)) == 1
    assert results[0] is not None and results[0] == arrival.at()


# -- finding 2: accounting ---------------------------------------------------------------------------------------------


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
    with held_collection():
        # Armed once the collection is held: starting it traverses the whole heap first, which late in a long shard
        # process took longer than this deadline (12.12: the 2e648faf full run), so a deadline armed before it measured
        # the helper's setup instead of the arrival.
        deadline = time.monotonic() + 5.0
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


# -- settling before a race test --------------------------------------------------------------------------------------


class _Marker:
    def __init__(self) -> None:
        self.me = self  # a cycle: only a collection frees it


class _Item:
    def __init__(self, module: Any, nodeid: str = "fake::test") -> None:
        self.module = module
        self.nodeid = nodeid


@pytest.fixture
def settle_seen_by_a_fixture() -> Any:
    """What a fixture of this test sees at its own setup: the settle must already have happened."""
    return harness.last_settle()


def test_this_race_test_was_settled_by_the_setup_hook_before_its_fixtures(
    request: pytest.FixtureRequest, settle_seen_by_a_fixture: Any
) -> None:
    """The wiring: tests/conftest.py's `tryfirst` setup hook settled for this very test (its module uses the harness),
    before this test's fixtures were set up (so before any fixture that creates something with an expiry)."""
    assert settle_seen_by_a_fixture is not None
    assert settle_seen_by_a_fixture[0] == request.node.nodeid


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


def test_settling_keeps_live_pending_tasks_in_the_deadline_report() -> None:
    """The deadline report finds asyncio tasks through the collector's object list; a settle must not hide them."""
    loop = asyncio.new_event_loop()
    task = loop.create_task(asyncio.sleep(3600), name="c11-pending-probe")
    try:
        assert "c11-pending-probe" in diagnostics._tasks_section()
        harness.settle_before_race_test(_Item(sys.modules[__name__], "this::tasks"))
        assert not task.done()
        assert "c11-pending-probe" in diagnostics._tasks_section()
    finally:
        task.cancel()
        loop.run_until_complete(asyncio.gather(task, return_exceptions=True))
        loop.close()


def _run_probe(script: str) -> dict[str, Any]:
    """Runs `script` in a fresh interpreter (its frozen generation and GC state are its own) and returns the JSON it
    prints on its last line prefixed with PROBE:."""
    # A probe's own pytest session must run exactly the node it names: neither the outer session's pytest variables nor
    # the shard runner's partition (`CI_TEST_SHARD`, which would deselect it) are inherited.
    env = {
        k: v for k, v in os.environ.items() if not k.startswith("PYTEST_") and k != "CI_TEST_SHARD"
    }
    env["RUNNER_DEADLINE_DIAG_DIR"] = str(REPO_ROOT / ".tmp" / "probe-deadline-diagnostics")
    done = subprocess.run(
        [sys.executable, "-c", script],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
    )
    lines = [line for line in done.stdout.splitlines() if line.startswith("PROBE:")]
    assert lines, (
        f"probe printed no result (exit {done.returncode}):\n{done.stdout[-3000:]}\n{done.stderr[-3000:]}"
    )
    return json.loads(lines[-1][len("PROBE:") :])  # type: ignore[no-any-return]


_PROBE_PRELUDE = """
import gc, json, sys, weakref
sys.path.insert(0, {root!r})

class Cycle:
    def __init__(self):
        self.me = self

def caller_frozen_cycle():
    c = Cycle()
    ref = weakref.ref(c)
    gc.freeze()  # the caller's own frozen object, which becomes cyclic garbage while frozen
    del c
    return ref

def gc_state(ref):
    from sqlalchemy import Engine, event
    from sqlalchemy.pool import Pool
    diag = sys.modules.get("tests.deadline_diagnostics")
    listeners = (
        [] if diag is None else
        [fn for target, kind, fn in ((Pool, "checkout", "_on_checkout"), (Pool, "checkin", "_on_checkin"),
                                       (Pool, "detach", "_on_detach"),
                                       (Engine, "before_cursor_execute", "_on_execute"))
         if getattr(diag, fn, None) is not None and event.contains(target, kind, getattr(diag, fn))]
    )
    return {{
        "frozen": gc.get_freeze_count(),
        "enabled": gc.isenabled(),
        "callbacks": [getattr(cb, "__qualname__", repr(cb)) for cb in gc.callbacks],
        "switch_interval": sys.getswitchinterval(),
        "listeners": listeners,
        "caller_object_alive": ref() is not None,
        "recording_sessions": 0 if diag is None else diag.active_sessions(),
        "checkouts_recorded": 0 if diag is None else len(diag._CHECKED_OUT),
    }}
"""


def test_settling_leaves_the_callers_frozen_objects_and_gc_state_alone() -> None:
    script = (
        _PROBE_PRELUDE.format(root=str(REPO_ROOT))
        + """
from tests import http_race_support as harness
ref = caller_frozen_cycle()
gc.disable()
before = gc_state(ref)
class Item:
    module = harness
    nodeid = "probe::settle"
for _ in range(60):  # more settles than any periodic schedule would need
    harness.settle_before_race_test(Item())
after = gc_state(ref)
gc.enable()
print("PROBE:" + json.dumps({"before": before, "after": after}))
"""
    )
    result = _run_probe(script)
    assert result["before"]["frozen"] > 0 and result["before"]["caller_object_alive"] is True
    assert result["after"] == result["before"]


def test_passing_failing_and_interrupted_sessions_end_their_recording_and_keep_the_callers_state() -> (
    None
):
    """Sequential pytest sessions in one interpreter, each running a race-harness test: one passes, one fails, one is
    interrupted, one passes again. During each, the report's hooks are active and exactly one recording session is
    open. After each, its recording session has ended and nothing it recorded is left; the report's process-level hooks
    stay registered exactly once (they are never removed: 12.9); the caller's collection state and frozen cycle are as
    they were before the first session."""
    node = (
        "tests/unit/test_gate_arrival_deadline.py::test_a_gate_never_reached_fails_at_its_deadline"
    )
    script = (
        _PROBE_PRELUDE.format(root=str(REPO_ROOT))
        + f"""
import pytest

class Fail:
    @pytest.hookimpl(tryfirst=True)
    def pytest_runtest_call(self, item):
        raise AssertionError("injected failure")

class Interrupt:
    @pytest.hookimpl(tryfirst=True)
    def pytest_runtest_call(self, item):
        raise KeyboardInterrupt

class Seen:
    # what the race test itself runs with: the report's hooks must be active in every session, the later ones included
    def __init__(self):
        self.during = None

    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_call(self, item):
        state = gc_state(ref)
        self.during = [state["callbacks"], state["listeners"], state["recording_sessions"]]
        yield

ref = caller_frozen_cycle()
before = gc_state(ref)
runs = []
during = []
for name, plugins in (("pass", []), ("fail", [Fail()]), ("interrupt", [Interrupt()]), ("pass-again", [])):
    seen = Seen()
    code = pytest.main([{node!r}, "-q", "-p", "no:cacheprovider"], plugins=[seen, *plugins])
    runs.append([name, int(code), gc_state(ref)])
    during.append([name, seen.during])
print("PROBE:" + json.dumps({{"before": before, "runs": runs, "during": during}}))
"""
    )
    result = _run_probe(script)
    assert [(name, code) for name, code, _state in result["runs"]] == [
        ("pass", 0),
        ("fail", 1),
        ("interrupt", 2),
        ("pass-again", 0),
    ]
    hooks = [["_on_gc"], ["_on_checkout", "_on_checkin", "_on_detach", "_on_execute"]]
    assert result["during"] == [
        [name, [*hooks, 1]] for name in ("pass", "fail", "interrupt", "pass-again")
    ]
    before = dict(result["before"])
    assert (before["callbacks"], before["listeners"]) == ([], [])  # nothing of the harness yet
    frozen_before = before.pop("frozen")
    expected = {**before, "callbacks": hooks[0], "listeners": hooks[1]}
    for name, _code, state in result["runs"]:
        state = dict(state)
        # Frozen objects can still be freed by reference count (a session drops modules and caches the caller froze),
        # so the count may fall; nothing may be added to the frozen generation, and the caller's frozen cycle survives.
        assert 0 < state.pop("frozen") <= frozen_before, name
        assert state == expected, name


_FAST_RACE_NODE = (
    "tests/unit/test_gate_arrival_deadline.py::test_a_gate_never_reached_fails_at_its_deadline"
)
_COLLECTION_NODE = (
    "tests/unit/test_gate_arrival_deadline.py::"
    "test_completed_collection_time_never_goes_backwards_and_a_running_one_is_reported_apart"
)


def test_a_nested_session_leaves_its_outer_sessions_hooks_in_place() -> None:
    """Luna 12.9: a real inner `pytest.main()` run from inside an outer session's test, passing, failing or interrupted.
    On return the outer session still has the report's hooks, and its own race test (one that needs the collection
    callback) passes."""
    script = (
        _PROBE_PRELUDE.format(root=str(REPO_ROOT))
        + f"""
import pytest

class Fail:
    @pytest.hookimpl(tryfirst=True)
    def pytest_runtest_call(self, item):
        raise AssertionError("injected failure")

class Interrupt:
    @pytest.hookimpl(tryfirst=True)
    def pytest_runtest_call(self, item):
        raise KeyboardInterrupt

class Nest:
    def __init__(self, plugins):
        self.plugins = plugins
        self.inner = None
        self.after = None

    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_call(self, item):
        if self.inner is None:
            from tests import deadline_diagnostics as diagnostics
            outer_session = diagnostics.current_session()
            self.inner = int(pytest.main([{_FAST_RACE_NODE!r}, "-q", "-p", "no:cacheprovider"], plugins=self.plugins))
            state = gc_state(ref)
            # the outer session's own recording session is current again, and still open
            current = diagnostics.current_session()
            self.after = [state["callbacks"], state["listeners"], current is not None and current == outer_session]
        yield

ref = caller_frozen_cycle()
runs = []
for name, plugins in (("pass", []), ("fail", [Fail()]), ("interrupt", [Interrupt()])):
    nest = Nest(plugins)
    outer = int(pytest.main([{_COLLECTION_NODE!r}, "-q", "-p", "no:cacheprovider"], plugins=[nest]))
    runs.append([name, nest.inner, outer, nest.after])
print("PROBE:" + json.dumps({{"runs": runs}}))
"""
    )
    result = _run_probe(script)
    after = [["_on_gc"], ["_on_checkout", "_on_checkin", "_on_detach", "_on_execute"], True]
    assert result["runs"] == [
        ["pass", 0, 0, after],
        ["fail", 1, 0, after],
        ["interrupt", 2, 0, after],
    ]


_WORKER_PRELUDE = """
import asyncio, os, re, tempfile, threading
import pytest
from sqlalchemy import Engine, create_engine, event, text
from tests import http_race_support as harness
from tests import deadline_diagnostics as diagnostics

workdir = tempfile.mkdtemp(prefix="c11-retained-")
engine = create_engine("sqlite:///" + os.path.join(workdir, "probe.db"))  # a real QueuePool
"""


def test_a_session_ending_while_a_retained_worker_dispatches_leaves_the_worker_intact() -> None:
    """Luna 12.9: a worker is parked inside a caller-owned class-level statement listener (SQLAlchemy is iterating the
    listener collection) when the session ends. When it resumes, its statement completes."""
    script = (
        _PROBE_PRELUDE.format(root=str(REPO_ROOT))
        + _WORKER_PRELUDE
        + f"""
parked, release = threading.Event(), threading.Event()

def park(conn, cursor, statement, *rest):
    if threading.current_thread().name == "retained-worker":
        parked.set()
        release.wait(30)

event.listen(Engine, "before_cursor_execute", park)  # the caller's own, registered after the report's
outcome = {{}}

def work():
    try:
        with engine.connect() as connection:
            outcome["result"] = connection.execute(text("SELECT 1")).scalar_one()
    except BaseException as exc:
        outcome["error"] = repr(exc)

class StartWorker:
    thread = None

    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_call(self, item):
        StartWorker.thread = threading.Thread(target=work, name="retained-worker", daemon=True)
        StartWorker.thread.start()
        assert parked.wait(10)
        yield

code = int(pytest.main([{_FAST_RACE_NODE!r}, "-q", "-p", "no:cacheprovider"], plugins=[StartWorker()]))
release.set()  # the session has ended; the worker resumes inside the dispatch
StartWorker.thread.join(10)
caller_listener_kept = event.contains(Engine, "before_cursor_execute", park)
event.remove(Engine, "before_cursor_execute", park)
engine.dispose()
print("PROBE:" + json.dumps({{"code": code, "outcome": outcome, "caller_listener_kept": caller_listener_kept}}))
"""
    )
    result = _run_probe(script)
    assert result == {"code": 0, "outcome": {"result": 1}, "caller_listener_kept": True}


def test_a_retained_worker_does_not_enter_a_later_sessions_report() -> None:
    """Luna 12.9: a worker holds a pooled connection (parked in application code) when its session ends, alongside a
    retained request and an open event loop with a pending task. While it is still running, the next session's report
    keeps them apart from that session's own; once it has finished, the next session reports no checkout at all."""
    script = (
        _PROBE_PRELUDE.format(root=str(REPO_ROOT))
        + _WORKER_PRELUDE
        + f"""
holding, release = threading.Event(), threading.Event()

def app_work():
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
        holding.set()
        release.wait(30)  # in application code, holding the connection

class EarlierSession:
    thread = None
    request = None
    loop = None
    task = None

    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_call(self, item):
        EarlierSession.thread = threading.Thread(target=app_work, name="retained-worker", daemon=True)
        EarlierSession.thread.start()
        assert holding.wait(10)
        EarlierSession.request = harness.run_in_thread("c11-earlier-request", lambda: release.wait(30))
        EarlierSession.loop = asyncio.new_event_loop()
        EarlierSession.task = EarlierSession.loop.create_task(asyncio.sleep(3600), name="c11-earlier-task")
        yield

class Capture:
    def __init__(self):
        self.report = None

    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_call(self, item):
        self.report = {{
            "pool": diagnostics._pool_section([engine]),
            "requests": diagnostics._requests_section(()),
            "tasks": diagnostics._tasks_section(),
            "checked_out": engine.pool.checkedout(),
        }}
        yield

codes = [int(pytest.main([{_FAST_RACE_NODE!r}, "-q", "-p", "no:cacheprovider"], plugins=[EarlierSession()]))]
while_running = Capture()
codes.append(int(pytest.main([{_FAST_RACE_NODE!r}, "-q", "-p", "no:cacheprovider"], plugins=[while_running])))
release.set()
EarlierSession.thread.join(10)
EarlierSession.request.done.wait(10)
after_finish = Capture()
codes.append(int(pytest.main([{_FAST_RACE_NODE!r}, "-q", "-p", "no:cacheprovider"], plugins=[after_finish])))
EarlierSession.task.cancel()
EarlierSession.loop.run_until_complete(asyncio.gather(EarlierSession.task, return_exceptions=True))
EarlierSession.loop.close()
engine.dispose()
print("PROBE:" + json.dumps({{"codes": codes, "while_running": while_running.report, "after_finish": after_finish.report}}))
"""
    )
    result = _run_probe(script)
    assert result["codes"] == [0, 0, 0]
    running, finished = result["while_running"], result["after_finish"]
    detail = json.dumps(result, indent=1)
    # still running: the connection really is checked out, but by an earlier session's worker
    assert running["checked_out"] == 1, detail
    assert re.search(r"^- 0 connection\(s\) checked out in this session", running["pool"], re.M), (
        detail
    )
    assert "retained-worker" in running["pool"].split("earlier session", 1)[-1], detail
    for section, name in (("requests", "c11-earlier-request"), ("tasks", "c11-earlier-task")):
        current, _sep, earlier = running[section].partition("earlier session")
        assert name not in current and name in earlier, detail
    # finished after its session ended: its checkin was seen, nothing is reported as checked out
    assert finished["checked_out"] == 0, detail
    assert re.search(r"^- 0 connection\(s\) checked out in this session", finished["pool"], re.M), (
        detail
    )
    assert "retained-worker" not in finished["pool"].split("recent events", 1)[0], detail


def test_a_detached_connection_is_not_reported_as_checked_out(tmp_path: Path) -> None:
    """Luna 12.11: a connection detached from its pool (SQLAlchemy `Connection.detach()`, which the advisory-lock
    cleanup fallback uses) never checks in. The report must not keep it as an outstanding checkout."""
    engine = create_engine(f"sqlite:///{tmp_path / 'detach.db'}")
    try:

        def detach_one() -> None:
            connection = engine.connect()
            connection.detach()
            connection.close()

        threads = [threading.Thread(target=detach_one, name=f"c11-detached-{i}") for i in range(3)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(10)
        assert engine.pool.checkedout() == 0  # type: ignore[attr-defined]
        assert "c11-detached" not in diagnostics._pool_section([engine]).split("recent events")[0]
    finally:
        engine.dispose()


def test_a_resumed_earlier_session_worker_makes_the_attribution_explicitly_approximate() -> None:
    """Luna 12.11: a request started in session A resumes during session B and checks a connection out again. The
    report cannot know whose that checkout is, so it says so instead of presenting it as B's alone."""
    script = (
        _PROBE_PRELUDE.format(root=str(REPO_ROOT))
        + _WORKER_PRELUDE
        + f"""
holding, resume, again, release = threading.Event(), threading.Event(), threading.Event(), threading.Event()

def app_work():
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
        holding.set()
        resume.wait(30)
        connection.execute(text("SELECT 2"))
    with engine.connect() as connection:  # a new checkout, made while session B is current
        connection.execute(text("SELECT 3"))
        again.set()
        release.wait(30)

class SessionA:
    request = None

    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_call(self, item):
        SessionA.request = harness.run_in_thread("c11-session-a-request", app_work)
        assert holding.wait(10)
        yield

class SessionB:
    pool = None

    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_call(self, item):
        resume.set()
        assert again.wait(10)
        SessionB.pool = diagnostics._pool_section([engine])
        yield

codes = [int(pytest.main([{_FAST_RACE_NODE!r}, "-q", "-p", "no:cacheprovider"], plugins=[SessionA()]))]
codes.append(int(pytest.main([{_FAST_RACE_NODE!r}, "-q", "-p", "no:cacheprovider"], plugins=[SessionB()])))
release.set()
SessionA.request.done.wait(10)
engine.dispose()
print("PROBE:" + json.dumps({{"codes": codes, "pool": SessionB.pool}}))
"""
    )
    result = _run_probe(script)
    assert result["codes"] == [0, 0]
    assert "attribution is approximate" in result["pool"], result["pool"]
    assert "c11-session-a-request" in result["pool"], result["pool"]


def test_the_report_hooks_are_installed_only_at_an_explicit_boundary_and_completely() -> None:
    """Luna 12.11: the hooks were installed as a side effect of the harness's first import (possibly during another
    thread's class-level dispatch), and an interrupted installation was never completed. Importing the harness now
    installs nothing; registering a gate or request without the installation (outside a pytest session) is refused;
    an installation interrupted part-way is completed by the next one, each hook exactly once."""
    script = (
        _PROBE_PRELUDE.format(root=str(REPO_ROOT))
        + """
from sqlalchemy import event as sa_event
from tests import http_race_support as harness
from tests import deadline_diagnostics as diagnostics
ref = caller_frozen_cycle()
after_import = gc_state(ref)
try:
    harness.Request("outside-a-session")
    refused = None
except RuntimeError as exc:
    refused = str(exc)
real_listen = sa_event.listen
calls = []
def listen_once_then_interrupt(*args, **kwargs):
    calls.append(1)
    if len(calls) == 2:
        raise KeyboardInterrupt
    return real_listen(*args, **kwargs)
sa_event.listen = listen_once_then_interrupt
try:
    diagnostics.install()
    interrupted = False
except KeyboardInterrupt:
    interrupted = True
sa_event.listen = real_listen
diagnostics.install()
completed = gc_state(ref)
diagnostics.install()
again = gc_state(ref)
print("PROBE:" + json.dumps({"after_import": after_import, "refused": refused, "interrupted": interrupted,
                             "completed": completed, "again": again}))
"""
    )
    result = _run_probe(script)
    assert (result["after_import"]["callbacks"], result["after_import"]["listeners"]) == ([], [])
    assert result["refused"] is not None and "pytest_sessionstart" in result["refused"]
    assert result["interrupted"] is True
    for state in (result["completed"], result["again"]):
        assert state["callbacks"] == ["_on_gc"]
        assert state["listeners"] == ["_on_checkout", "_on_checkin", "_on_detach", "_on_execute"]


# -- the gate judged by its published arrival -------------------------------------------------------------------------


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


# -- finding 4: the helper restores state and leaves nothing behind on every path ---------------------------------------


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


@pytest.mark.parametrize("enabled", [False, True])
def test_the_collection_helper_keeps_a_startup_failure_and_leaves_nothing_behind(
    enabled: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    def cannot_start(_self: threading.Thread) -> None:
        raise RuntimeError("can't start new thread")

    was = gc.isenabled()
    (gc.enable if enabled else gc.disable)()
    try:
        monkeypatch.setattr(threading.Thread, "start", cannot_start)
        with pytest.raises(RuntimeError, match="can't start new thread"), held_collection():
            pytest.fail("the body must not run when the collector cannot start")
        monkeypatch.undo()
        assert gc.isenabled() is enabled  # the prior setting, restored
        assert not [
            o for o in gc.get_objects() if isinstance(o, _Held)
        ]  # no held finalizer left for later
        assert not [t for t in threading.enumerate() if t.name == "collector"]
    finally:
        monkeypatch.undo()
        (gc.enable if was else gc.disable)()
