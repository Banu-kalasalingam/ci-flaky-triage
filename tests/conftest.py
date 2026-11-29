"""Shared pytest configuration.

Tests listed in ci/quarantine.json are known to be flaky. They still run,
but are marked xfail(strict=False) so they cannot block the build.
"""
import json
from pathlib import Path

import pytest

QUARANTINE_FILE = Path(__file__).resolve().parent.parent / "ci" / "quarantine.json"


def pytest_collection_modifyitems(config, items):
    try:
        quarantined = set(json.loads(QUARANTINE_FILE.read_text()).get("tests", []))
    except FileNotFoundError:
        return
    for item in items:
        if item.nodeid in quarantined:
            item.add_marker(pytest.mark.xfail(
                reason="quarantined flaky test (see ci/quarantine.json)", strict=False))
