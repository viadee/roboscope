"""With `ROBOSCOPE_E2E_REQUIRED=1` (Gate 10) a skipped browser test is a failure.

The record-and-replay tests were skipped everywhere for months, and nobody saw that
the recorder wrote keywords Browser library does not have.
"""

import os

import pytest


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    report = (yield).get_result()
    if (
        report.skipped
        and os.environ.get("ROBOSCOPE_E2E_REQUIRED")
        and item.get_closest_marker("integration")
    ):
        report.outcome = "failed"
        report.longrepr = f"must not be skipped here: {report.longrepr}"
