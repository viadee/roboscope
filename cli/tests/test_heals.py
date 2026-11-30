"""Self-healing suggestions in `roboscope failures`, and `--apply-heals`.

Fixtures are real Robot Framework runs. `FakeHeal.py` stands in for the
RoboScopeHeal library (which needs a browser): its `Heal Click` swaps a broken
selector for the one given in HEALS and appends the same `heal_audit.jsonl`
record next to output.xml that `RoboScopeHeal.heal_report.append_heal_audit`
writes. Whether the test then passes decides confirmed or suspect.
"""

import json
from datetime import UTC, datetime
from pathlib import Path

from test_cli import roboscope
from test_failures import run_suite

FAKE_HEAL = """
import json
from datetime import datetime, timezone
from pathlib import Path
from robot.libraries.BuiltIn import BuiltIn

HEALS = {"id=old-login": "[data-testid=login]", "#gone": "#here", "id=old-buy": "text=Buy"}
HEALS_PER_TEST = {("id=old-buy", "Other Buy Works"): "id=buy-now"}

def heal_click(selector, *args):
    variables = BuiltIn().get_variables()
    healed = HEALS_PER_TEST.get((selector, variables["${TEST NAME}"]), HEALS.get(selector))
    if healed is None:
        return
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "test_name": variables["${TEST NAME}"],
        "keyword": "Click",
        "original_selector": selector,
        "healed_selector": healed,
        "confidence": 0.9,
        "source": "transposition",
    }
    with open(Path(variables["${OUTPUT DIR}"]) / "heal_audit.jsonl", "a") as f:
        f.write(json.dumps(record) + "\\n")
"""

SUITE = """\
*** Settings ***
Library    FakeHeal.py
Resource    ${CURDIR}/shop.resource

*** Test Cases ***
Login Works
    Heal Click    id=old-login
    Heal Click    \\#gone    timeout=5s

Checkout Works
    Buy
    Fail    total is wrong
"""

RESOURCE = """\
*** Settings ***
Library    FakeHeal.py

*** Keywords ***
Buy
    Heal Click    id=old-buy
"""


def run(tmp_path, suite=SUITE):
    (tmp_path / "FakeHeal.py").write_text(FAKE_HEAL)
    (tmp_path / "shop.resource").write_text(RESOURCE)
    return run_suite(tmp_path, suite, "shop.robot")


def snapshot(tmp_path):
    return {p: p.read_bytes() for p in tmp_path.iterdir() if p.suffix in (".robot", ".resource")}


def test_confirmed_heal_is_shown_as_a_diff_and_no_file_changes(tmp_path):
    output = run(tmp_path)
    before = snapshot(tmp_path)

    result = roboscope("failures", str(output))

    assert result.returncode == 0, result.stderr
    text = result.stdout
    assert "heals: 2 confirmed, 1 suspect" in text
    assert "shop.robot:7  Shop.Login Works" in text
    assert "-    Heal Click    id=old-login" in text
    assert "+    Heal Click    [data-testid=login]" in text
    # escapes and further arguments are kept as written
    assert "-    Heal Click    \\#gone    timeout=5s" in text
    assert "+    Heal Click    \\#here    timeout=5s" in text
    assert "--apply-heals" in text
    assert snapshot(tmp_path) == before


def test_heal_from_a_failed_test_is_suspect_without_a_diff(tmp_path):
    output = run(tmp_path)

    text = roboscope("failures", str(output)).stdout

    assert "] suspect  " in text
    assert "shop.resource:6  Shop.Checkout Works" in text
    assert "    Click  id=old-buy -> text=Buy  test failed, never applied" in text
    assert "+    Heal Click    text=Buy" not in text


def test_swap_recorded_by_a_passing_and_a_failing_test_is_suspect(tmp_path):
    suite = SUITE.replace("Checkout Works\n", "Quick Buy Works\n    Buy\n\nCheckout Works\n")
    output = run(tmp_path, suite)
    resource_before = (tmp_path / "shop.resource").read_bytes()

    result = roboscope("failures", str(output), "--apply-heals")

    assert "heals: 2 confirmed, 1 suspect" in result.stdout
    assert "applied 2 heals" in result.stdout
    assert (tmp_path / "shop.resource").read_bytes() == resource_before


def test_confirmed_swap_on_a_line_a_failed_test_healed_differently_is_not_applied(tmp_path):
    suite = SUITE.replace("Checkout Works\n", "Other Buy Works\n    Buy\n\nCheckout Works\n")
    output = run(tmp_path, suite)
    resource_before = (tmp_path / "shop.resource").read_bytes()

    result = roboscope("failures", str(output), "--apply-heals")

    assert "Click  id=old-buy -> id=buy-now  not applicable: conflicting heals" in result.stdout
    assert (tmp_path / "shop.resource").read_bytes() == resource_before


def test_apply_heals_writes_only_confirmed_suggestions(tmp_path):
    output = run(tmp_path)
    resource_before = (tmp_path / "shop.resource").read_bytes()

    result = roboscope("failures", str(output), "--apply-heals")

    assert result.returncode == 0, result.stderr
    suite = (tmp_path / "shop.robot").read_text()
    assert "    Heal Click    [data-testid=login]\n" in suite
    assert "    Heal Click    \\#here    timeout=5s\n" in suite
    assert "old-login" not in suite
    # the suspect heal lives in the resource file, which stays untouched
    assert (tmp_path / "shop.resource").read_bytes() == resource_before
    assert "applied 2 heals" in result.stdout


def test_apply_heals_twice_changes_nothing_the_second_time(tmp_path):
    output = run(tmp_path)
    roboscope("failures", str(output), "--apply-heals")
    after_first = snapshot(tmp_path)

    result = roboscope("failures", str(output), "--apply-heals")

    assert result.returncode == 0, result.stderr
    assert "applied 0 heals" in result.stdout
    assert "already applied" in result.stdout
    assert snapshot(tmp_path) == after_first


def test_confirmed_heal_in_a_resource_file_is_found(tmp_path):
    suite = SUITE.replace("    Fail    total is wrong\n", "")
    output = run(tmp_path, suite)

    result = roboscope("failures", str(output), "--apply-heals")

    assert "heals: 3 confirmed, 0 suspect" in result.stdout
    assert "    Heal Click    text=Buy\n" in (tmp_path / "shop.resource").read_text()


def test_selector_used_on_two_lines_is_not_applied(tmp_path):
    suite = SUITE.replace(
        "    Heal Click    id=old-login\n", "    Heal Click    id=old-login\n" * 2
    )
    output = run(tmp_path, suite)
    before = snapshot(tmp_path)

    result = roboscope("failures", str(output), "--apply-heals")

    assert "id=old-login -> [data-testid=login]  not applicable: 2 matching lines" in result.stdout
    assert (tmp_path / "shop.robot").read_text().count("id=old-login") == 2
    assert snapshot(tmp_path) != before  # the other confirmed heal was applied


def test_heals_from_an_earlier_or_a_later_run_in_the_same_directory_are_ignored(tmp_path):
    output = run(tmp_path)
    record = {
        "test_name": "Login Works",
        "keyword": "Click",
        "healed_selector": "id=other",
        "confidence": 0.9,
        "source": "transposition",
    }
    earlier = {**record, "timestamp": datetime(2020, 1, 1, tzinfo=UTC).isoformat()}
    later = {**record, "timestamp": datetime.now(UTC).isoformat()}
    audit = Path(output).parent / "heal_audit.jsonl"
    audit.write_text(
        json.dumps({**earlier, "original_selector": "id=ancient"})
        + "\n"
        + audit.read_text()
        + json.dumps({**later, "original_selector": "id=future"})
        + "\n"
    )

    text = roboscope("failures", str(output)).stdout

    assert "id=ancient" not in text
    assert "id=future" not in text
    assert "heals: 2 confirmed, 1 suspect" in text


def test_more_than_ten_heals_are_counted_but_all_confirmed_are_applied(tmp_path):
    heals = "".join(f'"{i}": "id=new-{i}", ' for i in range(12))
    (tmp_path / "FakeHeal.py").write_text(FAKE_HEAL.replace("HEALS = {", "HEALS = {" + heals))
    calls = "".join(f"    Heal Click    {i}\n" for i in range(12))
    suite = "*** Settings ***\nLibrary    FakeHeal.py\n\n*** Test Cases ***\nMany\n" + calls
    output = run_suite(tmp_path, suite, "shop.robot")

    result = roboscope("failures", str(output), "--apply-heals")

    assert "heals: 12 confirmed, 0 suspect" in result.stdout
    assert "+2 more heals not shown" in result.stdout
    assert "applied 12 heals" in result.stdout
    assert (tmp_path / "shop.robot").read_text().count("id=new-") == 12


def test_same_literal_selector_in_a_test_that_did_not_record_the_heal_is_not_patched(tmp_path):
    suite = SUITE.replace(
        "Checkout Works\n",
        "Other Login Works\n    Fail    before the heal\n    Heal Click    id=old-login\n\n"
        "Checkout Works\n",
    ).replace("    Heal Click    id=old-login\n", "    Heal Click    ${LOGIN}\n", 1)
    suite = suite.replace(
        "*** Test Cases ***", "*** Variables ***\n${LOGIN}    id=old-login\n\n*** Test Cases ***"
    )
    output = run(tmp_path, suite)

    result = roboscope("failures", str(output), "--apply-heals")

    assert "id=old-login -> [data-testid=login]  not applicable: line not found" in result.stdout
    assert (tmp_path / "shop.robot").read_text().count("Heal Click    id=old-login") == 1
    assert "[data-testid=login]" not in (tmp_path / "shop.robot").read_text()


def test_no_heal_section_without_an_audit_file(tmp_path):
    output = run_suite(tmp_path, "*** Test Cases ***\nOk\n    No Operation\n", "ok.robot")

    text = roboscope("failures", str(output)).stdout

    assert "heals" not in text


def test_json_lists_heals_with_outcome_and_diff(tmp_path):
    output = run(tmp_path)

    data = json.loads(roboscope("failures", str(output), "--json").stdout)

    heals = data["heals"]
    assert (heals["confirmed"], heals["suspect"]) == (2, 1)
    login = next(h for h in heals["entries"] if h["original"] == "id=old-login")
    assert login["outcome"] == "confirmed"
    assert login["line"] == 7
    assert login["before"] == "    Heal Click    id=old-login"
    assert login["after"] == "    Heal Click    [data-testid=login]"
    buy = next(h for h in heals["entries"] if h["original"] == "id=old-buy")
    assert buy["outcome"] == "suspect"
    assert buy["after"] is None
