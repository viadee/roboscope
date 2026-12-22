"""`roboscope keywords`: overview, search and full documentation, driven as a command."""

import json
import os
import re
import subprocess
import textwrap

import pytest


def roboscope(*args, cwd, env=None):
    return subprocess.run(
        ["roboscope", *args],
        check=False,
        capture_output=True,
        encoding="utf-8",
        cwd=cwd,
        env={**os.environ, **(env or {})},
    )


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(text).lstrip())


@pytest.fixture
def project(tmp_path):
    write(
        tmp_path / "tests" / "orders.robot",
        """
        *** Settings ***
        Library     Collections
        Library     ../libs/OrderLib.py
        Resource    ../resources/common.resource

        *** Test Cases ***
        Create Order
            Log Into Shop    admin
            Create Order    42

        *** Keywords ***
        Create Order
            [Arguments]    ${id}
            Log    ${id}
        """,
    )
    write(
        tmp_path / "resources" / "common.resource",
        """
        *** Settings ***
        Library     String

        *** Keywords ***
        Log Into Shop
            [Documentation]    Logs into the shop as the given user.
            ...
            ...    The password is read from the environment.
            [Arguments]    ${user}    ${role}=buyer
            Log    ${user}
        """,
    )
    write(
        tmp_path / "libs" / "OrderLib.py",
        '''
        def create_order(order_id, priority="normal"):
            """Creates an order through the back end."""


        def cancel_order(order_id):
            """Cancels an order."""
        ''',
    )
    # Files in hidden directories and virtual environments are not the project's.
    write(tmp_path / ".venv" / "lib" / "x.resource", "*** Keywords ***\nHidden\n    No Operation\n")
    return tmp_path


def test_without_arguments_lists_libraries_with_keyword_counts_only(project):
    result = roboscope("keywords", cwd=project)

    assert result.returncode == 0, result.stderr
    lines = result.stdout.splitlines()
    assert "tests/orders.robot  1" in lines
    assert "resources/common.resource  1" in lines
    assert "OrderLib  2" in lines
    # Standard library counts vary between Robot Framework versions.
    for library in ("BuiltIn", "Collections", "String"):
        assert any(re.fullmatch(rf"{library}  [1-9]\d*", line) for line in lines), library
    assert "Log Into Shop" not in result.stdout
    assert "Hidden" not in result.stdout


def test_overview_follows_resolution_order(project):
    # Suite files, then resource files, then other libraries, then standard libraries.
    lines = roboscope("keywords", cwd=project).stdout.splitlines()

    labels = [line.split("  ")[0] for line in lines]
    assert labels == [
        "tests/orders.robot",
        "resources/common.resource",
        "OrderLib",
        "BuiltIn",
        "Collections",
        "String",
    ]


def test_blank_term_prints_the_overview(project):
    result = roboscope("keywords", " ", cwd=project)

    assert result.stdout.splitlines()[0] == "tests/orders.robot  1"


def test_search_prints_name_and_signature_project_keywords_first(project):
    result = roboscope("keywords", "create order", cwd=project)

    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [
        "Create Order  id  [tests/orders.robot]",
        "Create Order  order_id, priority=normal  [OrderLib]",
    ]


def test_search_matches_every_word_ignoring_case_spaces_and_underscores(project):
    result = roboscope("keywords", "ORDER  cancel_", cwd=project)

    assert result.stdout.splitlines() == ["Cancel Order  order_id  [OrderLib]"]


def test_search_term_may_be_several_unquoted_words(project):
    result = roboscope("keywords", "cancel", "order", cwd=project)

    assert result.stdout.splitlines() == ["Cancel Order  order_id  [OrderLib]"]


def test_long_signatures_are_shortened_but_keep_their_source(project):
    params = ", ".join(f"parameter_number_{i}=None" for i in range(20))
    write(project / "libs" / "WideLib.py", f"def wide_keyword({params}):\n    pass\n")
    write(
        project / "resources" / "wide.resource", "*** Settings ***\nLibrary    ../libs/WideLib.py\n"
    )

    line = roboscope("keywords", "wide keyword", cwd=project).stdout.splitlines()[0]

    assert len(line) == 160
    assert line.startswith("Wide Keyword  parameter_number_0=None, ")
    assert line.endswith("...  [WideLib]")


def test_search_output_is_capped(project):
    result = roboscope("keywords", "e", cwd=project)

    lines = result.stdout.splitlines()
    assert len(lines) == 31
    assert lines[0] == "Create Order  id  [tests/orders.robot]"
    assert lines[-1].startswith("... ") and lines[-1].endswith(" more, refine the term")


def test_search_without_hits_says_so(project):
    result = roboscope("keywords", "frobnicate", cwd=project)

    assert result.returncode == 1
    assert "No keyword matches 'frobnicate'" in result.stdout


def test_doc_prints_the_full_documentation_of_one_keyword(project):
    result = roboscope("keywords", "--doc", "log into shop", cwd=project)

    assert result.returncode == 0, result.stderr
    assert result.stdout == (
        "Log Into Shop  [resources/common.resource]\n"
        "Arguments: user, role=buyer\n"
        "\n"
        "Logs into the shop as the given user.\n"
        "\n"
        "The password is read from the environment.\n"
    )


def test_doc_picks_the_keyword_robot_framework_would_use(project):
    result = roboscope("keywords", "--doc", "Create Order", cwd=project)

    # A suite file's own keyword wins over a resource's and a library's.
    write(project / "a.resource", "*** Keywords ***\nCreate Order\n    No Operation\n")

    result = roboscope("keywords", "--doc", "Create Order", cwd=project)

    lines = result.stdout.splitlines()
    assert lines[0] == "Create Order  [tests/orders.robot]"
    assert lines[2] == "Also in: a.resource, OrderLib (in resolution order)"


def test_doc_accepts_a_resource_qualified_name(project):
    result = roboscope("keywords", "--doc", "common.Log Into Shop", cwd=project)

    assert result.stdout.startswith("Log Into Shop  [resources/common.resource]\n")


def test_library_import_arguments_are_used(project):
    write(
        project / "libs" / "ApiLib.py",
        """
        class ApiLib:
            def __init__(self, url):
                self.url = url

            def call_api(self):
                pass
        """,
    )
    write(
        project / "resources" / "api.resource",
        "*** Settings ***\nLibrary    ../libs/ApiLib.py    http://localhost\n",
    )

    result = roboscope("keywords", cwd=project)

    assert "ApiLib  1" in result.stdout.splitlines()


def test_doc_accepts_a_library_qualified_name(project):
    result = roboscope("keywords", "--doc", "OrderLib.Create Order", cwd=project)

    assert result.stdout.splitlines()[:2] == [
        "Create Order  [OrderLib]",
        "Arguments: order_id, priority=normal",
    ]
    assert "Creates an order through the back end." in result.stdout


def test_doc_is_capped(project):
    write(
        project / "resources" / "long.resource",
        "*** Keywords ***\nLong One\n    [Documentation]    " + "x" * 5000 + "\n    No Operation\n",
    )

    result = roboscope("keywords", "--doc", "Long One", cwd=project)

    assert "x" * 4000 in result.stdout
    assert "x" * 4001 not in result.stdout
    assert result.stdout.rstrip().endswith("... 1000 more characters")


def test_doc_of_unknown_keyword_fails(project):
    result = roboscope("keywords", "--doc", "Frobnicate", cwd=project)

    assert result.returncode == 1
    assert "No keyword named 'Frobnicate'" in result.stdout


def test_libraries_come_from_the_projects_python_environment(project, tmp_path_factory):
    site = tmp_path_factory.mktemp("site")
    (site / "ShopLib.py").write_text("def open_shop():\n    pass\n")
    write(
        project / "resources" / "shop.resource",
        "*** Settings ***\nLibrary    ShopLib\nLibrary    NotInstalledLib\n",
    )

    with_lib = roboscope("keywords", cwd=project, env={"PYTHONPATH": str(site)})
    without_lib = roboscope("keywords", cwd=project)

    assert "ShopLib  1" in with_lib.stdout.splitlines()
    assert "ShopLib  not importable: " in without_lib.stdout
    assert "NotInstalledLib  not importable: " in with_lib.stdout


def test_json_on_request(project):
    overview = json.loads(roboscope("keywords", "--json", cwd=project).stdout)
    search = json.loads(roboscope("keywords", "cancel", "--json", cwd=project).stdout)
    doc = json.loads(roboscope("keywords", "--doc", "Cancel Order", "--json", cwd=project).stdout)

    assert overview["sources"][2] == {"source": "OrderLib", "keywords": 2, "error": None}
    assert search == {
        "hits": [{"name": "Cancel Order", "source": "OrderLib", "args": "order_id"}],
        "more": 0,
    }
    assert doc == {
        "name": "Cancel Order",
        "source": "OrderLib",
        "args": "order_id",
        "doc": "Cancels an order.",
        "also_in": [],
    }


def test_json_misses_fail_like_text_misses(project):
    search = roboscope("keywords", "frobnicate", "--json", cwd=project)
    doc = roboscope("keywords", "--doc", "Frobnicate", "--json", cwd=project)

    assert search.returncode == 1
    assert json.loads(search.stdout) == {"hits": [], "more": 0}
    assert doc.returncode == 1
    assert json.loads(doc.stdout) == {"error": "No keyword named 'Frobnicate'."}


def test_help_explains_the_three_levels(project):
    result = roboscope("keywords", "--help", cwd=project)

    assert result.returncode == 0
    assert "roboscope keywords TERM" in result.stdout
    assert "--doc NAME" in result.stdout


def test_makes_no_network_calls(project, tmp_path_factory):
    guard = tmp_path_factory.mktemp("guard")
    (guard / "sitecustomize.py").write_text(
        "import socket\n"
        "class _Refused(socket.socket):\n"
        "    def __init__(self, *a, **k):\n"
        "        raise SystemExit('network access attempted')\n"
        "socket.socket = _Refused\n"
    )

    for args in [(), ("order",), ("--doc", "Cancel Order")]:
        result = roboscope("keywords", *args, cwd=project, env={"PYTHONPATH": str(guard)})
        assert result.returncode == 0, result.stderr
