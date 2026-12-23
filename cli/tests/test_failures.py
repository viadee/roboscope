"""`roboscope failures`: the failure digest of an existing output.xml.

Fixtures are real Robot Framework runs. `FakeBrowser.py` raises the errors a
browser library raises, so no browser is needed.
"""

import json
import subprocess
import sys
import textwrap

from test_cli import roboscope

FAKE_BROWSER = """
from robot.api import logger

def click(selector, timeout="10s"):
    logger.info(f'<a href="shot-{selector[-2:]}.png"><img src="shot-{selector[-2:]}.png"></a>', html=True)
    if "buy" in selector:
        rows = "\\n".join(
            f'    {i}) <button class="buy" data-sku="SKU-{i:04}">Buy now</button> '
            f'aka get_by_test_id("buy-{i}")'
            for i in range(1, 31)
        )
        raise AssertionError(
            f"Error: strict mode violation: locator('{selector}') resolved to 30 elements:\\n"
            f"{rows}\\n\\nCall log:\\n  - waiting for locator('{selector}')"
        )
    raise AssertionError(
        f"TimeoutError: locator.click: Timeout 10000ms exceeded.\\n"
        f"Call log:\\n  - waiting for locator('{selector}')"
    )

def type_text(selector, text):
    raise AssertionError("element is not editable")
"""


def run_suite(tmp_path, robot_text, name="suite.robot"):
    """Run a real suite and return the path of its output.xml."""
    (tmp_path / "FakeBrowser.py").write_text(FAKE_BROWSER)
    (tmp_path / name).write_text(textwrap.dedent(robot_text))
    out = tmp_path / "results"
    subprocess.run(
        [
            sys.executable,
            "-m",
            "robot",
            "--outputdir",
            str(out),
            "--consolecolors",
            "off",
            str(tmp_path / name),
        ],
        check=False,
        capture_output=True,
        cwd=tmp_path,
    )
    assert (out / "output.xml").exists()
    return out / "output.xml"


SHOP = """\
*** Settings ***
Library    FakeBrowser.py

*** Test Cases ***
Checkout Works
    Open Shop
    Buy Product    button.buy

Search Works
    No Operation

*** Keywords ***
Open Shop
    No Operation

Buy Product
    [Arguments]    ${locator}
    Click    ${locator}    timeout=5s
"""


def test_digest_names_test_file_line_chain_message_locator_and_log(tmp_path):
    output = run_suite(tmp_path, SHOP, "shop.robot")

    result = roboscope("failures", str(output))

    assert result.returncode == 0, result.stderr
    text = result.stdout
    assert "1 of 2 tests failed" in text
    assert "Shop.Checkout Works" in text
    assert "shop.robot:5" in text
    assert "Buy Product  button.buy > FakeBrowser.Click  ${locator}  timeout=5s" in text
    assert "locator: button.buy" in text
    assert "strict mode violation: locator('button.buy') resolved to 30 elements" in text
    assert f"log: {output.parent / 'log.html'}" in text
    assert "shot-uy.png" in text


def test_strict_mode_error_is_reduced_to_a_few_lines(tmp_path):
    output = run_suite(tmp_path, SHOP, "shop.robot")

    text = roboscope("failures", str(output)).stdout

    assert "SKU-0002" not in text
    assert len(text.splitlines()) <= 10
    # about 150 tokens per failure, one token ~ 4 characters
    assert len(text) <= 150 * 4 + 200


def test_fifty_tests_failing_in_the_same_login_keyword_give_one_entry(tmp_path):
    rows = "\n".join(f"User {i:02}    user{i}" for i in range(50))
    suite = (
        "*** Settings ***\nLibrary    FakeBrowser.py\nTest Template    Login As\n\n"
        f"*** Test Cases ***\n{rows}\n\n"
        "*** Keywords ***\nLogin As\n    [Arguments]    ${user}\n"
        "    Type Text    id=user    ${user}\n"
    )
    output = run_suite(tmp_path, suite, "login.robot")

    text = roboscope("failures", str(output)).stdout

    assert "50 of 50 tests failed, 1 cause" in text
    assert "[1] 50x " in text
    assert "login.robot:6  Login.User 00" in text
    assert "Login.User 49" not in text
    assert text.count("element is not editable") == 1
    # the user argument differs per test, the failing keyword's locator does not
    assert "locator: id=user" in text


def test_at_most_ten_failures_written_out_the_rest_counted(tmp_path):
    tests = "\n".join(f"Case {i:02}\n    Click    id=element-{i:02}" for i in range(13))
    output = run_suite(
        tmp_path,
        f"*** Settings ***\nLibrary    FakeBrowser.py\n\n*** Test Cases ***\n{tests}\n",
        "many.robot",
    )

    text = roboscope("failures", str(output)).stdout

    assert "13 of 13 tests failed, 13 causes" in text
    assert "Many.Case 09" in text
    assert "Many.Case 10" not in text
    assert "+3 more causes (3 tests) not shown" in text
    assert len(text) <= 10 * 150 * 4 + 200


def test_locator_is_found_from_arguments_without_library_knowledge(tmp_path):
    suite = """\
    *** Settings ***
    Library    FakeBrowser.py

    *** Test Cases ***
    Xpath Argument Not Quoted In Message
        Type Text    //form[@id='signup']//input[2]    secret text

    Plain Builtin Failure
        Should Be Equal    1    2
    """
    output = run_suite(tmp_path, suite, "loc.robot")

    text = roboscope("failures", str(output)).stdout

    assert "locator: //form[@id='signup']//input[2]" in text
    builtin_entry = text.split("Loc.Plain Builtin Failure")[1]
    assert "locator:" not in builtin_entry


def test_suite_setup_failure_points_at_the_setup_keyword(tmp_path):
    suite = """\
    *** Settings ***
    Library    FakeBrowser.py
    Suite Setup    Click    \\#start

    *** Test Cases ***
    First
        No Operation
    Second
        No Operation
    """
    output = run_suite(tmp_path, suite, "setup.robot")

    text = roboscope("failures", str(output)).stdout

    assert "2 of 2 tests failed, 1 cause" in text
    assert "suite setup of Setup: FakeBrowser.Click  \\#start" in text
    assert "locator: #start" in text


def test_json_on_request(tmp_path):
    output = run_suite(tmp_path, SHOP, "shop.robot")

    result = roboscope("failures", str(output), "--json")

    data = json.loads(result.stdout)
    assert data["tests"] == 2
    assert data["failed"] == 1
    [cause] = data["causes"]
    assert cause["count"] == 1
    assert cause["tests"] == ["Shop.Checkout Works"]
    assert cause["line"] == 5
    assert cause["locator"] == "button.buy"
    assert cause["chain"][-1] == {"name": "FakeBrowser.Click", "args": ["${locator}", "timeout=5s"]}


def test_passing_run_says_so(tmp_path):
    output = run_suite(tmp_path, "*** Test Cases ***\nOk\n    No Operation\n", "ok.robot")

    result = roboscope("failures", str(output))

    assert result.returncode == 0
    assert result.stdout.startswith("0 of 1 tests failed")


def test_unreadable_output_is_an_error(tmp_path):
    result = roboscope("failures", str(tmp_path / "missing.xml"))

    assert result.returncode == 2
    assert "missing.xml" in result.stderr


def test_suite_teardown_failure_points_at_the_teardown_keyword(tmp_path):
    suite = """\
    *** Settings ***
    Library    FakeBrowser.py
    Suite Teardown    Click    id=close

    *** Test Cases ***
    Passes
        No Operation
    """
    output = run_suite(tmp_path, suite, "td.robot")

    result = roboscope("failures", str(output))

    assert result.returncode == 0, result.stderr
    assert "1 of 1 tests failed, 1 cause" in result.stdout
    assert "suite teardown of Td: FakeBrowser.Click  id=close" in result.stdout


def test_long_names_keep_the_location_and_the_budget(tmp_path):
    name = "Very Long Test Name " * 20
    keyword = "A Keyword With A Rather Long Descriptive Name " * 3
    suite = f"""\
    *** Settings ***
    Library    FakeBrowser.py

    *** Test Cases ***
    {name.strip()}
        {keyword.strip()}    {"x" * 200}

    *** Keywords ***
    {keyword.strip()}
        [Arguments]    ${{arg}}
        Click    css=div.{"y" * 200}    timeout=1s
    """
    output = run_suite(tmp_path, suite, "long.robot")

    text = roboscope("failures", str(output)).stdout

    entry = text.split("\n[1] ")[1]
    assert "long.robot:5" in entry.splitlines()[0]
    # about 150 tokens per failure at ~4 characters per token
    assert len(entry) <= 650, entry


def test_the_element_that_covers_a_click_is_named():
    from roboscope.failure_digest import _shorten

    message = (
        "TimeoutError: locator.click: Timeout 10000ms exceeded.\nCall log:\n"
        "  - waiting for locator('text=\"Go\"')\n  - attempting click action\n"
        '  - <aside id="cmp-ui" class="a very long list of classes that nobody needs"></aside>'
        " intercepts pointer events\n  - retrying\n"
    )
    first, cover, rest = _shorten(message)
    assert first.startswith("TimeoutError")
    assert cover.startswith('<aside id="cmp-ui"') and cover.endswith("intercepts pointer events")
    assert len(cover) <= 80 and rest == "(+4 lines)"
