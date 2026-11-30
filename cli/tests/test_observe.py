"""`roboscope observe` through the command line, against the engine stand-in's page."""

import json
import os
import subprocess
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
HTML = [{"tag": "body", "attributes": {}}, {"tag": "html", "attributes": {}}]


def element(tag, role, name, text="", attributes=None, ancestors=(), n=1):
    """One item as the page-side reduction produces it (ancestors nearest first)."""
    return {
        "tag": tag,
        "attributes": attributes or {},
        "text": text,
        "aria_role": role,
        "aria_name": name,
        "ancestors": [*ancestors, *HTML],
        "in_shadow_dom": False,
        "n": n,
    }


def form(form_id):
    return {"tag": "form", "attributes": {"id": form_id}}


HOME = element("a", "link", "Home", "Home", {"href": "#a"}, [{"tag": "nav", "attributes": {}}])
CUSTOMER = element(
    "input",
    "textbox",
    "Customer",
    attributes={"name": "customer", "data-testid": "customer"},
    ancestors=[{"tag": "label", "attributes": {}}, form("order-form")],
)
SAVE_ORDER = element("button", "button", "Save", "Save", {"class": "btn"}, [form("order-form")])
SAVE_SEARCH = element("button", "button", "Save", "Save", {"class": "btn"}, [form("search-form")])
TWO_SAVES = {
    "items": [HOME, CUSTOMER, SAVE_ORDER, SAVE_SEARCH],
    "matches": {
        'role=link[name="Home"]': [0],
        '[data-testid="customer"]': [1],
        'role=button[name="Save"]': [2, 3],
        'text="Save"': [2, 3],
        "#order-form button.btn": [2],
        "#search-form button.btn": [3],
    },
}


@pytest.fixture
def roboscope(tmp_path):
    env = {**os.environ, "ROBOSCOPE_ENGINE": "standin_engine", "PYTHONPATH": str(TESTS_DIR)}

    def run(*args, page=None, cap=None, extra_env=None):
        e = {**env, **(extra_env or {})}
        if page is not None:
            path = tmp_path / "page.json"
            path.write_text(json.dumps({"title": "Orders", "url": "file:///site/", **page}))
            e["STANDIN_PAGE"] = str(path)
        if cap is not None:
            e["STANDIN_CAP"] = str(cap)
        return subprocess.run(
            ["roboscope", *args], check=False, capture_output=True, text=True, env=e, cwd=tmp_path
        )

    (tmp_path / "targets.toml").write_text('[site]\ntechnology = "web"\n')  # observe needs one
    run("session", "start")
    return run


def test_digest_prints_one_verified_unique_locator_per_element(roboscope):
    result = roboscope("observe", page=TWO_SAVES)

    assert (result.returncode, result.stderr) == (0, "")
    assert result.stdout == (
        'page "Orders"  file:///site/  4 elements, 4 distinct\n'
        'link "Home"  role=link[name="Home"]\n'
        'textbox "Customer"  [data-testid="customer"]\n'
        'button "Save"  #order-form button.btn\n'
        'button "Save"  #search-form button.btn\n'
        "full page: .roboscope/observe/default.json\n"
    )


def test_element_without_unique_locator_says_so(roboscope):
    amount = element("input", "spinbutton", "Amount", attributes={"type": "number"})
    page = {"items": [amount, amount | {"aria_name": "Total"}], "matches": {}}

    lines = roboscope("observe", page=page).stdout.splitlines()

    assert lines[1:3] == [
        'spinbutton "Amount"  no unique locator',
        'spinbutton "Total"  no unique locator',
    ]


def test_locator_robot_framework_would_rewrite_is_never_printed(roboscope):
    # `${AMOUNT}` would be resolved as a variable, so what was verified is not what was printed.
    pay = element("button", "button", "Pay ${AMOUNT}", "Pay ${AMOUNT}")
    page = {"items": [pay], "matches": {'role=button[name="Pay ${AMOUNT}"]': [0]}}

    lines = roboscope("observe", page=page).stdout.splitlines()

    assert lines[1] == 'button "Pay ${AMOUNT}"  no unique locator'


def rows(n):
    cell = [
        {"tag": "td", "attributes": {}},
        {"tag": "tr", "attributes": {}},
        {"tag": "table", "attributes": {"id": "orders"}},
    ]
    open_button = element("button", "button", "Open", "Open", {"class": "btn"}, cell, n=n)
    return {
        "items": [HOME, open_button],
        "matches": {
            'role=link[name="Home"]': [0],
            'role=button[name="Open"]': [1] * n + [0],  # one more "Open" outside the table
            "#orders button.btn": [1] * n,
        },
    }


def test_repeated_elements_appear_once_with_a_count_and_an_address_pattern(roboscope):
    out = roboscope("observe", page=rows(200)).stdout

    assert 'button "Open" x200  #orders button.btn >> nth=<i>\n' in out
    assert "201 elements, 2 distinct" in out


def test_digest_size_does_not_grow_with_the_table(roboscope):
    small = roboscope("observe", page=rows(20)).stdout
    large = roboscope("observe", page=rows(20000)).stdout

    assert len(large) - len(small) == 6  # only the two counts grow, by three digits each


def many(n):
    items = [
        element("a", "link", f"Link {i}", f"Link {i}", {"href": f"#{i}", "id": f"link-{i}"})
        for i in range(n)
    ]
    return {"items": items, "matches": {f"#link-{i}": [i] for i in range(n)}}


def test_digest_stays_within_its_budget_and_counts_the_rest(roboscope):
    result = roboscope("observe", page=many(500))

    assert result.returncode == 0
    assert len(result.stdout) <= 2400
    lines = result.stdout.splitlines()
    assert lines[1] == 'link "Link 0"  #link-0'
    shown = len(lines) - 3
    assert lines[-2] == f"... {500 - shown} more distinct elements, see the full page"
    assert lines[-1] == "full page: .roboscope/observe/default.json"


def test_page_data_is_transferred_below_the_engine_string_cap(roboscope, tmp_path):
    # The reduced page is far larger than the engine's cap, yet nothing is cut off.
    page = many(500)
    assert len(json.dumps(page["items"])) > 50 * 1000

    result = roboscope("observe", page=page, cap=1000)

    assert result.returncode == 0, result.stderr
    full = json.loads((tmp_path / ".roboscope" / "observe" / "default.json").read_text())
    assert len(full["items"]) == 500


def test_a_result_shortened_by_the_engine_is_an_error_not_a_wrong_digest(roboscope):
    result = roboscope("observe", page=TWO_SAVES, cap=500)

    assert result.returncode == 2
    assert result.stderr == "error: the engine shortened a 900-character result\n"


def test_full_page_artifact_holds_every_element_and_stays_out_of_git(roboscope, tmp_path):
    roboscope("observe", page=rows(200))

    folder = tmp_path / ".roboscope" / "observe"
    full = json.loads((folder / "default.json").read_text())
    assert (full["title"], full["url"]) == ("Orders", "file:///site/")
    assert [(i["aria_name"], i["n"], i["locator"]) for i in full["items"]] == [
        ("Home", 1, 'role=link[name="Home"]'),
        ("Open", 200, "#orders button.btn"),
    ]
    assert full["items"][1]["ancestors"][2] == {"tag": "table", "attributes": {"id": "orders"}}
    assert (folder / ".gitignore").read_text() == "*\n"


def test_secrets_on_the_page_are_masked_in_digest_and_artifact(roboscope, tmp_path):
    secret = "hunter2-very-secret"
    field = element("input", "textbox", secret, attributes={"value": secret, "id": "pw"})
    page = {"items": [field], "matches": {"#pw": [0]}}
    (tmp_path / "targets.toml").write_text('[site]\nsecrets = ["PW"]\n')

    out = roboscope("observe", page=page, extra_env={"PW": secret}).stdout

    assert out.splitlines()[1] == 'textbox "***"  #pw'
    full = (tmp_path / ".roboscope" / "observe" / "default.json").read_text()
    assert secret not in full and "***" in full


def test_json_output(roboscope):
    result = roboscope("observe", "--json", page=rows(3))

    assert json.loads(result.stdout) == {
        "page": {"title": "Orders", "url": "file:///site/", "distinct": 2},
        "elements": [
            {"role": "link", "name": "Home", "count": 1, "locator": 'role=link[name="Home"]'},
            {"role": "button", "name": "Open", "count": 3, "locator": "#orders button.btn"},
        ],
        "more": 0,
        "artifact": ".roboscope/observe/default.json",
    }


def test_without_an_open_page_observe_fails_with_the_reason(roboscope):
    result = roboscope("observe")

    assert result.returncode == 2
    assert result.stderr == "error: cannot observe the page: Error: Browser has no open page\n"


def test_observe_needs_a_session(roboscope):
    result = roboscope("observe", "--session", "nope", page=TWO_SAVES)

    assert result.returncode == 2
    assert "no session 'nope'" in result.stderr


def test_help_states_the_budget(roboscope):
    out = roboscope("observe", "--help").stdout

    assert "2400 characters" in out and "no unique locator" in out and "nth=<i>" in out
