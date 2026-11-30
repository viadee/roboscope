"""ADR-0004 — the backend consumes the `robotframework-roboscope` CLI
distribution (`cli/`, via `[tool.uv.sources]`) for the logic both share.

Pins that the package is installed in the backend environment and its pure
failure digest works on a real output.xml produced here.
"""

import io

from robot import run
from roboscope.failure_digest import build

SUITE = """\
*** Test Cases ***
Passes
    Log    ok

Fails
    Should Be Equal    actual    expected
"""


def test_failure_digest_from_cli_package(tmp_path):
    (tmp_path / "suite.robot").write_text(SUITE)
    run(
        str(tmp_path / "suite.robot"),
        outputdir=str(tmp_path),
        stdout=io.StringIO(),
        stderr=io.StringIO(),
    )

    digest = build(tmp_path / "output.xml")

    assert (digest["tests"], digest["failed"]) == (2, 1)
    [cause] = digest["causes"]
    assert cause["tests"] == ["Suite.Fails"]
    assert cause["chain"][-1]["name"] == "BuiltIn.Should Be Equal"
    assert cause["message"] == ["actual != expected"]
