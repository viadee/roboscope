"""The target map and its guard rail, driven as commands against the engine stand-in."""

import json
import os
import socket
import subprocess
import tomllib
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent


@pytest.fixture
def env():
    return {**os.environ, "ROBOSCOPE_ENGINE": "standin_engine", "PYTHONPATH": str(TESTS_DIR)}


@pytest.fixture
def roboscope(tmp_path, env):
    def run(*args):
        return subprocess.run(
            ["roboscope", *args],
            check=False,
            capture_output=True,
            encoding="utf-8",
            env=env,
            cwd=tmp_path,
        )

    return run


def add_shop(roboscope):
    result = roboscope(
        "targets", "add", "shop",
        "--technology", "web",
        "--access", "browser UI",
        "--library", "Browser",
        "--address", "https://shop.test.local",
        "--address", "*.cdn.test.local",
        "--secret", "SHOP_PASSWORD",
    )  # fmt: skip
    assert result.returncode == 0, result.stderr
    return result


def test_without_a_target_map_reading_says_how_to_create_one(roboscope):
    result = roboscope("targets")

    assert result.returncode == 0
    assert "no target map" in result.stdout and "roboscope targets add" in result.stdout


def test_targets_are_added_to_a_plain_file_and_read_one_line_each(roboscope, tmp_path):
    assert add_shop(roboscope).stdout == (
        "shop  web  Browser  browser UI  https://shop.test.local *.cdn.test.local"
        "  secrets: SHOP_PASSWORD\n"
    )
    roboscope("targets", "add", "orders-db", "--technology", "database", "--address", "db:5432")

    assert roboscope("targets").stdout == (
        "shop  web  Browser  browser UI  https://shop.test.local *.cdn.test.local"
        "  secrets: SHOP_PASSWORD\n"
        "orders-db  database  ?  ?  db:5432\n"
    )
    text = (tmp_path / "targets.toml").read_text()
    assert text.startswith("#")  # explains itself to the human who edits it
    assert tomllib.loads(text)["shop"] == {
        "technology": "web",
        "access": "browser UI",
        "library": "Browser",
        "addresses": ["https://shop.test.local", "*.cdn.test.local"],
        "secrets": ["SHOP_PASSWORD"],
    }


def test_a_hand_edited_map_is_read(roboscope, tmp_path):
    (tmp_path / "targets.toml").write_text(
        '[crm]\ntechnology = "web"  # comment\naddresses = ["https://crm.test"]\n'
    )

    assert roboscope("targets").stdout == "crm  web  ?  ?  https://crm.test\n"
    listing = json.loads(roboscope("targets", "--json").stdout)
    assert listing == {"crm": {"technology": "web", "addresses": ["https://crm.test"]}}


def test_adding_an_existing_target_is_refused(roboscope):
    add_shop(roboscope)

    result = roboscope("targets", "add", "shop", "--address", "https://other")
    assert result.returncode == 2
    assert "already in targets.toml" in result.stderr


def test_a_broken_map_stops_every_command(roboscope, tmp_path):
    (tmp_path / "targets.toml").write_text("[shop\n")

    for args in [("targets",), ("session", "list"), ("keywords",)]:
        result = roboscope(*args)
        assert result.returncode == 2
        assert result.stderr.startswith("error: targets.toml")

    (tmp_path / "targets.toml").write_text('[shop]\naddresses = "https://shop"\n')
    result = roboscope("targets")
    assert result.returncode == 2
    assert "shop" in result.stderr and "addresses" in result.stderr


def test_without_a_target_map_only_steps_that_touch_no_target_run(roboscope):
    roboscope("session", "start")

    for step in [("Go To", "https://shop.test.local"), ("Click", "id=ok")]:
        result = roboscope("step", *step)
        assert result.returncode == 2
        assert "no target map" in result.stderr and "Stop and ask the user" in result.stderr
    # BuiltIn keywords touch no target, whatever their arguments say ...
    out = roboscope("step", "Set Variable", "https://anywhere").stdout
    assert out == "PASS  https://anywhere\n"
    assert roboscope("step", "BuiltIn.Set Variable", "x").stdout == "PASS  x\n"
    # ... except those that run other keywords or Python.
    for keyword in ["Run Keyword", "Evaluate", "Wait Until Keyword Succeeds", "Import Library"]:
        assert roboscope("step", keyword, "Go To").returncode == 2


def test_a_step_may_touch_only_allowed_addresses(roboscope):
    add_shop(roboscope)
    roboscope("targets", "add", "orders-db", "--address", "db:5432", "--address", "127.0.0.1")
    roboscope("session", "start")

    for step in [
        ("Go To", "https://shop.test.local/login?next=/"),
        ("Go To", "https://IMG.cdn.test.local:8443/a.png"),
        ("Connect", "db_host=db:5432"),
        ("Connect", "postgresql://user@db:5432/orders"),
        ("Connect", "127.0.0.1:1521"),
        ("Connect", "db:5433"),  # not recognisable as an address on its own: not caught
        ("Click", "div.item"),  # a CSS locator, not an address
        ("Click", "text=See https://shop.test.local"),
    ]:
        result = roboscope("step", *step)
        assert (result.returncode, result.stdout) == (0, "PASS\n"), (step, result.stderr)

    for step, address in [
        (("Go To", "https://shop.prod.example"), "https://shop.prod.example"),
        (("Go To", "http://shop.test.local.evil.example"), "http://shop.test.local.evil.example"),
        (("Connect", "host=db.prod"), "db.prod"),
        (("Connect", "remote_url=jdbc:postgresql://db:5433/x"), "postgresql://db:5433/x"),
        (("Connect", "10.0.0.7"), "10.0.0.7"),
        (("Click", "text=See https://other.example"), "https://other.example"),
    ]:
        result = roboscope("step", *step)
        assert result.returncode == 2, step
        assert result.stderr.startswith(f"error: {address} is not an allowed address")
        assert "Stop and ask the user" in result.stderr


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_facts_report_the_setup_and_probe_only_the_map_addresses(roboscope, env, tmp_path):
    # Record every connection the roboscope process opens.
    (tmp_path / "sitecustomize.py").write_text(
        "import socket, os\n"
        "_real = socket.create_connection\n"
        "def _record(address, *a, **k):\n"
        "    open(os.path.join(os.path.dirname(__file__), 'probed'), 'a').write(f'{address}\\n')\n"
        "    return _real(address, *a, **k)\n"
        "socket.create_connection = _record\n"
    )
    env["PYTHONPATH"] += os.pathsep + str(tmp_path)
    listening = socket.create_server(("127.0.0.1", 0))
    up, down = listening.getsockname()[1], free_port()
    roboscope("targets", "add", "app", "--address", f"127.0.0.1:{up}")
    roboscope("targets", "add", "db", "--address", f"127.0.0.1:{down}", "--address", "*.test")

    with listening:
        result = roboscope("facts")

    lines = result.stdout.splitlines()
    assert result.returncode == 0
    assert [line.split(":")[0] for line in lines[:4]] == [
        "os", "python", "robotframework", "libraries"
    ]  # fmt: skip
    assert lines[4:] == [
        f"app  127.0.0.1:{up}  reachable",
        f"db  127.0.0.1:{down}  unreachable (Connection refused)",
        "db  *.test  pattern, not probed",
    ]
    probed = sorted((tmp_path / "probed").read_text().splitlines())
    assert probed == sorted([f"('127.0.0.1', {up})", f"('127.0.0.1', {down})"])
    facts = json.loads(roboscope("facts", "--json").stdout)
    assert facts["robotframework"].startswith("7.")


def test_facts_without_a_target_map_open_no_connection(roboscope, env, tmp_path):
    (tmp_path / "sitecustomize.py").write_text(
        "import socket\n"
        "def _refuse(*a, **k):\n"
        "    raise SystemExit('network access attempted')\n"
        "socket.socket.connect = _refuse\n"
        "socket.create_connection = _refuse\n"
        "socket.getaddrinfo = _refuse\n"
    )
    env["PYTHONPATH"] += os.pathsep + str(tmp_path)

    result = roboscope("facts")

    assert result.returncode == 0, result.stderr
    assert (
        result.stdout.splitlines()[-1]
        == "targets: none in targets.toml; only its addresses are probed"
    )


def test_arguments_with_variables_are_checked_as_the_engine_resolves_them(roboscope, env):
    add_shop(roboscope)
    env |= {"SHOP_URL": "https://shop.test.local", "PROD_URL": "https://shop.prod.example"}
    roboscope("session", "start")

    assert roboscope("step", "Go To", "%{SHOP_URL}/login").returncode == 0
    refused = roboscope("step", "Go To", "%{PROD_URL}/login")
    assert refused.returncode == 2
    assert refused.stderr.startswith("error: https://shop.prod.example/login is not an allowed")

    # A value the engine returns shortened cannot be checked.
    env["PAD"] = "x" * 5000
    long = roboscope("step", "Go To", "%{PAD} https://shop.test.local")
    assert long.returncode == 2 and "too long to check" in long.stderr


def test_python_inside_a_step_needs_a_target_map_and_is_not_guessed_at(roboscope):
    roboscope("session", "start")
    # BuiltIn keywords that evaluate Python can open connections: they need a map.
    for step in [
        ("Should Be True", "__import__('urllib.request')"),
        ("Set Variable If", "True", "a", "b"),
        ("Set Variable", "${{ 1 + 1 }}"),
    ]:
        result = roboscope("step", *step)
        assert result.returncode == 2 and "no target map" in result.stderr, step

    add_shop(roboscope)
    result = roboscope("step", "Go To", "${{ 'https://' + 'evil.example' }}")
    assert result.returncode == 2 and "inline Python" in result.stderr


def test_extended_variable_syntax_is_python_and_is_refused_with_or_without_a_map(roboscope):
    # Robot Framework evaluates `${VAR.<expr>}` as Python, also inside a harmless BuiltIn.
    roboscope("session", "start")
    python = [
        ("Log", '${TEMPDIR.__class__(__import__("os").getcwd())}'),
        ("Set Variable", "${EMPTY.join(['a'])}"),
        ("Log", "${x}[${y.upper()}]"),  # nested inside item access
        ("Log", "%{HOME=${a.b}}"),  # inside an environment variable's default
        ("Log", "${1.real}"),
        # Resolved once unescaped by the keyword itself.
        ("Replace Variables", '\\${TEMPDIR.__class__(__import__("os").getcwd())}'),
        ("Get Variable Value", "\\${x.upper()}"),
        ("Log", "${${n}}"),  # the inner value could be an expression
        ("Log", "${SPACE * 999999999}"),
    ]
    for step in python:
        result = roboscope("step", *step)
        assert result.returncode == 2 and "extended variable syntax" in result.stderr, step

    add_shop(roboscope)
    # Browser's secret keywords resolve `$name` themselves, extended syntax included.
    python += [
        ("Fill Secret", "#pw", "$TEMPDIR.__class__(1)"),
        ("Fill Secret", "#pw", "secret=$x.upper()"),
    ]
    for step in [*python, ("Go To", "${URL.replace('shop', 'evil')}")]:
        result = roboscope("step", *step)
        assert result.returncode == 2 and "extended variable syntax" in result.stderr, step

    # Plain names, item access, numbers, environment variables, `${SPACE * n}` and `$`s run.
    for arg in [
        "${x}", "${my var}[0]", "${d}[${k}]", "${-1.5}", "%{HOME=a.b}", "${SPACE * 4}",
        "\\${x}", "$", "$5.00",
    ]:  # fmt: skip
        result = roboscope("step", "Should Be Equal", arg, arg)
        assert "extended variable syntax" not in result.stderr, arg
    # Evaluate's own `$name` syntax is Python by design and needs the map, nothing more.
    assert roboscope("step", "Evaluate", "$x.upper()").returncode != 2


def test_addresses_are_read_as_a_browser_reads_them(roboscope):
    add_shop(roboscope)
    roboscope("targets", "add", "db", "--address", "postgresql://db.internal:5432")
    roboscope("session", "start")

    for address in [
        "http://evil.example\\@shop.test.local",
        "https:evil.example",
        "https:\\\\evil.example",
        "http://[bad",
    ]:
        result = roboscope("step", "Go To", address)
        assert result.returncode == 2 and "Stop and ask" in result.stderr, address
    # `*` matches within one part of a host name only.
    assert roboscope("step", "Go To", "https://x.y.cdn.test.local").returncode == 2
    # An address without a port matches a map address with one: the host decides.
    assert roboscope("step", "Connect", "db_host=db.internal").returncode == 0


def test_a_map_with_an_unusable_address_is_rejected(roboscope, tmp_path):
    (tmp_path / "targets.toml").write_text('[shop]\naddresses = ["http://"]\n')

    result = roboscope("targets")
    assert result.returncode == 2
    assert "shop.addresses" in result.stderr and "http://" in result.stderr


def test_targets_add_takes_json_on_either_side_and_unicode(roboscope, tmp_path):
    out = roboscope("targets", "--json", "add", "crm", "--access", "UI 🙂").stdout
    assert json.loads(out) == {"crm": {"access": "UI 🙂"}}
    assert roboscope("targets", "add", "erp", "--secret", "not a name").returncode == 2


def test_observe_passes_the_guard_rail(roboscope):
    roboscope("session", "start")

    result = roboscope("observe")
    assert result.returncode == 2 and "no target map" in result.stderr


def test_only_session_execute_runs_keywords_in_the_engine():
    # Every keyword the CLI runs passes the guard rail; observers included (#77).
    import ast

    import roboscope as package

    calls = [
        f"{path.name}:{node.lineno}"
        for path in Path(package.__file__).parent.rglob("*.py")
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "step"
        and ast.unparse(node.func.value) == "engine"
    ]
    assert len(calls) == 2 and all(c.startswith("session.py:") for c in calls), calls
