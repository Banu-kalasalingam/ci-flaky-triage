"""Tiny pytest plugin: writes {nodeid: result} to the file in $CI_RESULTS_JSON.

Loaded with:  python -m pytest -p ci.results_plugin ...
Using our own JSON instead of parsing JUnit XML gives exact pytest node IDs,
which we need to re-run individual failed tests.
"""
import json
import os

_RESULTS = {}


def _failure_message(report):
    try:
        return report.longrepr.reprcrash.message
    except AttributeError:
        return str(report.longrepr)[-300:]


def pytest_runtest_logreport(report):
    record = (
        report.when == "call"
        or (report.when == "setup" and report.outcome != "passed")
        or (report.when == "teardown" and report.failed)
    )
    if not record:
        return
    outcome = report.outcome
    if hasattr(report, "wasxfail"):
        outcome = "xfailed" if report.skipped else "xpassed"
    entry = {"outcome": outcome, "duration": round(report.duration, 4), "phase": report.when}
    if report.failed:
        entry["message"] = _failure_message(report)
    _RESULTS[report.nodeid] = entry


def pytest_sessionfinish(session, exitstatus):
    path = os.environ.get("CI_RESULTS_JSON")
    if path:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(_RESULTS, fh, indent=2)
