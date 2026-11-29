"""Simulated external dependencies.

These deliberately behave non-deterministically so the CI pipeline has
realistic flaky tests to detect. Set CI_DEMO_FLAKY=0 to make them stable.
"""
import os
import random
import time


class ServiceUnavailable(Exception):
    pass


def flaky_enabled():
    return os.environ.get("CI_DEMO_FLAKY", "1") == "1"


def fetch_exchange_rate(currency):
    """Pretend to call a remote rate service that sometimes times out."""
    failure_rate = float(os.environ.get("CI_FLAKY_RATE", "0.3"))
    if flaky_enabled() and random.random() < failure_rate:
        raise ServiceUnavailable("simulated timeout: rate service unavailable")
    rates = {"USD": 83.0, "EUR": 90.0}
    return rates[currency.upper()]


def slow_operation():
    """Work whose duration varies, like a busy CI runner."""
    delay = random.uniform(0.01, 0.12) if flaky_enabled() else 0.01
    time.sleep(delay)
    return "done"
