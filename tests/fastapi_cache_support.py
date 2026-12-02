"""Test-only release of FastAPI's dependency-classification caches after every test (P15-C11-S03 T01).

FastAPI 0.141.1 classifies each dependency callable it meets (generator, async generator, coroutine) in three
`functools.lru_cache(maxsize=4096)` functions of `fastapi.dependencies.models`, keyed by a `_CallIdentity` that holds a
strong reference to the callable. Many tests install a per-app dependency override that is a bound method or a closure
(`AuthoringHarness._connection`, `lambda: principal`, a pooled-engine lambda), so a cache entry keeps the callable and,
through it, the application, harness, test client and everything they own alive for the rest of the process. Measured
over the first 250 tests of CI shard 2 of 8: 4.66 M live tracked objects (56 applications, 163 test clients) against
0.60 M with these caches cleared after each test, and the pre-test full collection of the race harness
(`tests.http_race_support.settle_before_race_test`) averaged 2.66 s against 0.27 s.

Clearing only discards memoised answers; FastAPI recomputes a classification when it next needs it, so no test result
depends on it. The clear runs as the last `pytest_runtest_teardown` implementation, after the test's ordinary fixture
finalizers (their teardown is pytest's own implementation of that hook), and so before the next test's setup, where
the pre-test collection runs.

The accessors are FastAPI-private. `require_caches()` checks them once, at session start, and stops the run with a
message that names what to do if a FastAPI upgrade moved them."""

from __future__ import annotations

import importlib
from collections.abc import Generator
from typing import Any

import pytest

MODULE = "fastapi.dependencies.models"
ACCESSORS = (
    "_is_gen_callable_cached",
    "_is_async_gen_callable_cached",
    "_is_coroutine_callable_cached",
)

_resolved: tuple[Any, ...] | None = None


def require_caches() -> tuple[Any, ...]:
    """The three cache objects, or a RuntimeError saying exactly what is missing and what to do about it."""
    global _resolved
    if _resolved is not None:
        return _resolved
    models = importlib.import_module(MODULE)
    missing = [
        name
        for name in ACCESSORS
        if not callable(getattr(getattr(models, name, None), "cache_clear", None))
    ]
    if missing:
        raise RuntimeError(
            f"tests/fastapi_cache_support.py: {MODULE} no longer provides {', '.join(missing)} as functools "
            "caches (expected after a FastAPI upgrade; written against FastAPI 0.141.1). Inspect "
            f"{MODULE} for the new classification caches and update ACCESSORS here. Without this cleanup, "
            "per-test dependency overrides stay reachable and the race harness's pre-test collection slows "
            "down by seconds per test (see this module's docstring)."
        )
    _resolved = tuple(getattr(models, name) for name in ACCESSORS)
    return _resolved


def clear_caches() -> None:
    for cache in require_caches():
        cache.cache_clear()


def check_at_session_start() -> None:
    """Called once from tests/conftest.py's `pytest_sessionstart`: one actionable stop, not an error per test."""
    try:
        require_caches()
    except RuntimeError as error:
        pytest.exit(str(error), returncode=4)


@pytest.hookimpl(wrapper=True, trylast=True)
def pytest_runtest_teardown(item: pytest.Item, nextitem: pytest.Item | None) -> Generator[None]:
    """Around every other implementation, so after the fixture finalizers of this test, and in `finally`: a finalizer
    that raises still leaves the caches cleared, and its original error propagates unchanged."""
    try:
        return (yield)
    finally:
        clear_caches()
