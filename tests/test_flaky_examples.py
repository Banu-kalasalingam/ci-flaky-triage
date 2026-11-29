"""Deliberately flaky tests that model two common real-world causes.

They exist so the pipeline's flaky-failure triage can be demonstrated and
measured. Ground truth: both tests below are flaky; every other test in the
suite is deterministic.
"""
import time

from app.network import fetch_exchange_rate, slow_operation


def test_exchange_rate_remote_call():
    # Cause: dependency on an unreliable external service.
    assert fetch_exchange_rate("usd") == 83.0


def test_slow_operation_within_budget():
    # Cause: timing assertion that depends on runner speed.
    start = time.perf_counter()
    slow_operation()
    elapsed = time.perf_counter() - start
    assert elapsed < 0.08, f"too slow: took {elapsed:.3f}s (budget 0.08s)"
