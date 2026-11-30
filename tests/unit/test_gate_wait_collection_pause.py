"""A gate's reach deadline is not charged for process-wide garbage-collection pauses (C11 E4 investigation, 2026-11-30).

The discriminating condition, reproduced here without a database: a full cyclic collection that starts while the test
thread is blocked waiting for the gate and lasts longer than the wait's budget. During it no thread of the process runs,
so the awaited event cannot be set before the collection ends. A plain wall-clock `Event.wait` (the old harness) times
out; `wait_for_event` (the corrected harness) does not count the measured pause and sees the event set right after it.
The pause is a real `gc.collect()` over prepared cyclic garbage, started only once the test thread is observed blocked
inside the wait; the measured pause must exceed the budget (asserted), otherwise the case fails as inconclusive.
"""

import gc
import sys
import threading
import time
from collections.abc import Callable
from typing import Any

import pytest

from tests import deadline_diagnostics as diagnostics
from tests import http_race_support as harness

pytestmark = pytest.mark.unit

BUDGET = 0.2
SAMPLE = 500_000
MAX_OBJECTS = 10_000_000


def _objects_for_a_pause_of(seconds: float) -> int:
    """How many collectable cycles a full collection in this process needs to take about `seconds`. Calibrated on the
    marginal cost per cycle (a full collection also traverses every live object, a fixed cost that grows with the
    process: a single timed sample would overstate the per-cycle cost in a large test process)."""
    gc.disable()
    try:
        started = time.perf_counter()
        gc.collect()
        fixed = time.perf_counter() - started
        sample = [_Cycle() for _ in range(SAMPLE)]
        del sample
        started = time.perf_counter()
        gc.collect()
        per_cycle = max(time.perf_counter() - started - fixed, 1e-3) / SAMPLE
    finally:
        gc.enable()
    return min(MAX_OBJECTS, max(SAMPLE, int(max(seconds - fixed, 0.0) / per_cycle)))


class _Cycle:
    __slots__ = ("other",)

    def __init__(self) -> None:
        self.other: Any = self


def _blocked_in_wait(ident: int, event: threading.Event) -> bool:
    """Whether thread `ident` is blocked in `event`'s own `Condition.wait` (not, say, in `Thread.start`'s wait)."""
    frame = sys._current_frames().get(ident)
    return (
        frame is not None
        and frame.f_code.co_name == "wait"
        and frame.f_code.co_filename.endswith("threading.py")
        and frame.f_locals.get("self") is event._cond  # type: ignore[attr-defined]
    )


def _collect_under(wait: Callable[[threading.Event], Any]) -> tuple[Any, float, float]:
    """Runs `wait(event)` on this thread while another thread, once this one is blocked in the wait, collects prepared
    cyclic garbage and then sets the event. Returns (wait's result, measured pause, seconds the wait took)."""
    event = threading.Event()
    waiter = threading.get_ident()
    measured: dict[str, float] = {}
    objects = _objects_for_a_pause_of(4 * BUDGET)
    gc.disable()  # the garbage must survive until the explicit collection
    try:
        garbage = [_Cycle() for _ in range(objects)]
        del garbage

        def collector() -> None:
            deadline = time.monotonic() + 10.0
            while not _blocked_in_wait(waiter, event):
                assert time.monotonic() < deadline, "the test thread never blocked in the wait"
                time.sleep(0.001)
            before = diagnostics.gc_paused_seconds()
            gc.collect()
            measured["pause"] = diagnostics.gc_paused_seconds() - before
            event.set()

        thread = threading.Thread(target=collector, name="collector", daemon=True)
        thread.start()
        started = time.monotonic()
        result = wait(event)
        took = time.monotonic() - started
        thread.join(10.0)
    finally:
        gc.enable()
    assert not thread.is_alive()
    pause = measured["pause"]
    # the pause must outlast the budget (else nothing discriminates) and stay inside the wall-clock ceiling (beyond
    # which the corrected wait gives up by design, see the ceiling test); otherwise the case is inconclusive
    low, high = 1.5 * BUDGET, 0.9 * harness.PAUSE_CEILING_FACTOR * BUDGET
    assert low <= pause <= high, (
        f"inconclusive: the collection paused {pause:.3f}s, not within [{low}, {high}]s"
    )
    return result, pause, took


@pytest.fixture
def roomy_ceiling(monkeypatch: pytest.MonkeyPatch) -> None:
    """The discriminating cases test the pause exclusion, not the ceiling (its own test below). A full collection in a
    large test process varies a few-fold around its calibrated size, so these cases widen the ceiling to keep the pause
    inside it; the precondition in `_collect_under` still requires a pause that outlasts the budget."""
    monkeypatch.setattr(harness, "PAUSE_CEILING_FACTOR", 20.0)


@pytest.mark.usefixtures("roomy_ceiling")
def test_the_condition_discriminates_a_plain_wall_clock_wait_times_out_during_the_pause() -> None:
    result, pause, took = _collect_under(lambda event: event.wait(BUDGET))
    assert result is False  # the old harness: the deadline expired inside the collection
    assert took >= pause * 0.9


@pytest.mark.usefixtures("roomy_ceiling")
def test_the_gate_wait_does_not_count_the_pause_and_sees_the_event_set_after_it() -> None:
    (reached, excluded), pause, took = _collect_under(
        lambda event: harness.wait_for_event(event, BUDGET)
    )
    assert reached is True, (
        f"pause={pause:.3f}s excluded={excluded:.3f}s took={took:.3f}s budget={BUDGET}s callbacks={gc.callbacks!r}"
    )
    assert excluded == pytest.approx(
        pause, abs=1e-6
    )  # exactly the measured collection, nothing else
    assert took >= pause * 0.9


def test_without_a_pause_an_unset_event_still_times_out_after_the_budget() -> None:
    event = threading.Event()
    started = time.monotonic()
    reached, _excluded = harness.wait_for_event(event, BUDGET)
    took = time.monotonic() - started
    assert reached is False
    assert BUDGET * 0.9 <= took < BUDGET * harness.PAUSE_CEILING_FACTOR + 1.0


def test_unbounded_pauses_never_extend_the_wait_past_its_wall_clock_ceiling(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # a collector that reports pausing as fast as the clock advances would otherwise never let the budget run out
    monkeypatch.setattr(diagnostics, "gc_paused_seconds", time.monotonic)
    event = threading.Event()
    started = time.monotonic()
    reached, _excluded = harness.wait_for_event(event, BUDGET)
    took = time.monotonic() - started
    assert reached is False
    assert (
        BUDGET * harness.PAUSE_CEILING_FACTOR * 0.9
        <= took
        < BUDGET * harness.PAUSE_CEILING_FACTOR + 1.0
    )


def test_a_long_collection_is_measured_and_listed_in_the_deadline_report(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(diagnostics, "GC_LONG_PAUSE", 0.0)
    before = diagnostics.gc_paused_seconds()
    gc.collect()
    assert diagnostics.gc_paused_seconds() > before
    section = diagnostics._gc_section()
    assert "generation=2" in section and "thread='MainThread'" in section
