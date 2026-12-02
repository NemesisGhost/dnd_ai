"""P15-C11-S03 T01: FastAPI's dependency-classification caches are released after every test.

A real pytest run (pytester, in process) executes two tests. The first builds an application whose dependency override
is a bound method of an object that refers back to the application (the shape of `AuthoringHarness._connection`), calls
it through a `TestClient` so FastAPI's own caches classify the override, and records a weak reference to the
application. The second test, in the same session, collects garbage and looks at that reference. With
`tests.fastapi_cache_support.pytest_runtest_teardown` installed as the sandbox conftest's hook the application is
collectable; without it (the negative control) the cache keeps it alive, which is the retention T01 removes. Nothing
here is timed.
"""

from __future__ import annotations

import textwrap

import pytest

import tests.fastapi_cache_support as support

pytest_plugins = ["pytester"]

TEST_FILE = textwrap.dedent(
    '''
    import gc
    import weakref

    from fastapi import Depends, FastAPI
    from fastapi.dependencies import models
    from fastapi.testclient import TestClient

    STATE = {}


    def real_dependency():
        return "real"


    class Harness:
        """Holds its application, and the application holds `self.provide`: a reference cycle, as in the harness."""

        def __init__(self):
            self.app = FastAPI()

            @self.app.get("/")
            def route(value: str = Depends(real_dependency)):
                return {"value": value}

            self.app.dependency_overrides[real_dependency] = self.provide

        def provide(self):
            return "overridden"


    def test_a_warms_the_real_caches():
        harness = Harness()
        with TestClient(harness.app) as client:
            assert client.get("/").json() == {"value": "overridden"}
        warmed = sum(
            cache.cache_info().currsize
            for cache in (
                models._is_gen_callable_cached,
                models._is_async_gen_callable_cached,
                models._is_coroutine_callable_cached,
            )
        )
        assert warmed > 0
        STATE["app"] = weakref.ref(harness.app)


    def test_b_looks_at_the_application():
        gc.collect()
        assert STATE["app"]() is None, "the application is still reachable"
    '''
)


@pytest.fixture
def sandbox(pytester: pytest.Pytester) -> pytest.Pytester:
    pytester.makepyfile(test_sandbox=TEST_FILE)
    return pytester


def test_the_application_is_collectable_after_the_real_teardown_path(
    sandbox: pytest.Pytester,
) -> None:
    sandbox.makeconftest(
        "from tests.fastapi_cache_support import pytest_runtest_teardown  # noqa: F401\n"
    )
    try:
        result = sandbox.runpytest_inprocess("-p", "no:cacheprovider", "-p", "no:asyncio")
        result.assert_outcomes(passed=2)
    finally:
        support.clear_caches()


def test_without_the_hook_the_cache_retains_the_application(sandbox: pytest.Pytester) -> None:
    """Negative control: the same two tests, hook bypassed. The second fails for the retention, and for nothing else."""
    try:
        result = sandbox.runpytest_inprocess("-p", "no:cacheprovider", "-p", "no:asyncio")
        result.assert_outcomes(passed=1, failed=1)
        result.stdout.fnmatch_lines(["*the application is still reachable*"])
    finally:
        support.clear_caches()


FAILING_FINALIZER_FILE = textwrap.dedent(
    """
    import pytest
    from fastapi import Depends, FastAPI
    from fastapi.dependencies import models
    from fastapi.testclient import TestClient

    CACHES = (
        models._is_gen_callable_cached,
        models._is_async_gen_callable_cached,
        models._is_coroutine_callable_cached,
    )


    def real_dependency():
        return "real"


    @pytest.fixture
    def warm_then_fail_to_finalize():
        app = FastAPI()

        @app.get("/")
        def route(value: str = Depends(real_dependency)):
            return {"value": value}

        app.dependency_overrides[real_dependency] = lambda: "overridden"
        with TestClient(app) as client:
            assert client.get("/").json() == {"value": "overridden"}
        assert all(cache.cache_info().currsize > 0 for cache in CACHES)
        yield
        raise RuntimeError("distinctive-finalizer-error-7f3a")


    def test_a_the_finalizer_fails(warm_then_fail_to_finalize):
        pass


    def test_b_the_next_test_sees_every_cache_cleared():
        sizes = [cache.cache_info().currsize for cache in CACHES]
        assert sizes == [0, 0, 0], sizes
    """
)


def test_a_failing_fixture_finalizer_is_reported_and_the_caches_are_still_cleared(
    pytester: pytest.Pytester,
) -> None:
    """The caches are checked directly (`cache_info().currsize`): the failure's traceback can itself keep objects
    alive, so a weak reference would not show whether the cleanup ran."""
    pytester.makepyfile(test_sandbox=FAILING_FINALIZER_FILE)
    pytester.makeconftest(
        "from tests.fastapi_cache_support import pytest_runtest_teardown  # noqa: F401\n"
    )
    try:
        result = pytester.runpytest_inprocess("-p", "no:cacheprovider", "-p", "no:asyncio")
        result.assert_outcomes(passed=2, errors=1)
        result.stdout.fnmatch_lines(["*RuntimeError: distinctive-finalizer-error-7f3a*"])
    finally:
        support.clear_caches()


def test_this_repositorys_conftest_installs_the_hook() -> None:
    """The hook the retention tests exercise is the one tests/conftest.py registers."""
    import tests.conftest as conftest

    assert conftest.pytest_runtest_teardown is support.pytest_runtest_teardown


def test_a_missing_accessor_stops_the_run_once_with_the_remedy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import fastapi.dependencies.models as models

    monkeypatch.setattr(support, "_resolved", None)
    monkeypatch.delattr(models, "_is_async_gen_callable_cached")
    with pytest.raises(RuntimeError, match=r"_is_async_gen_callable_cached.*update ACCESSORS"):
        support.require_caches()
    with pytest.raises(pytest.exit.Exception, match="update ACCESSORS"):
        support.check_at_session_start()
