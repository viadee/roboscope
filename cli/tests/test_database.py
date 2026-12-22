"""Database targets through the command line, against the engine stand-in's SQLite database.

The stand-in runs the SQL of DatabaseLibrary's keywords on a real SQLite file
(`STANDIN_DB`), so these tests see what a statement really did to the data.
"""

import json
import os
import sqlite3
import subprocess
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
DB_TARGET = '[orders-db]\ntechnology = "database"\naddresses = ["file:orders.db"]\n'


def make_db(path, orders=300, extra_tables=0):
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE customers (id INTEGER PRIMARY KEY, name TEXT, email TEXT)")
        db.execute(
            "CREATE TABLE orders (id INTEGER PRIMARY KEY, customer_id INTEGER, "
            "amount REAL, status TEXT)"
        )
        db.executemany(
            "INSERT INTO orders VALUES (?, ?, ?, ?)",
            [(i, i % 7, i * 1.5, "open") for i in range(1, orders + 1)],
        )
        for t in range(extra_tables):
            db.execute(f"CREATE TABLE audit_{t:03} (id INTEGER, entry TEXT, created TEXT)")


def count(path, table="orders"):
    with sqlite3.connect(path) as db:
        return db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


@pytest.fixture
def roboscope(tmp_path):
    env = {
        **os.environ,
        "ROBOSCOPE_ENGINE": "standin_engine",
        "PYTHONPATH": str(TESTS_DIR),
        "STANDIN_DB": str(tmp_path / "orders.db"),
        "KW": "Execute Sql String",
    }

    def run(*args):
        return subprocess.run(
            ["roboscope", *args],
            check=False,
            capture_output=True,
            encoding="utf-8",
            env=env,
            cwd=tmp_path,
        )

    (tmp_path / "targets.toml").write_text(DB_TARGET)
    run("session", "start")
    return run


def connect(roboscope):
    result = roboscope("step", "Connect To Database", "sqlite3", "orders.db")
    assert result.returncode == 0, result.stderr


def test_schema_digest_lists_tables_and_columns(roboscope, tmp_path):
    make_db(tmp_path / "orders.db")
    connect(roboscope)

    result = roboscope("observe", "--target", "orders-db")

    assert (result.returncode, result.stderr) == (0, "")
    assert result.stdout == (
        "database orders-db  sqlite3  2 tables, 7 columns\n"
        "customers: id INTEGER, name TEXT, email TEXT\n"
        "orders: id INTEGER, customer_id INTEGER, amount REAL, status TEXT\n"
        "full schema: .roboscope/observe/default.orders-db.json\n"
    )


def test_schema_digest_stays_within_its_budget_and_the_artifact_holds_every_table(
    roboscope, tmp_path
):
    make_db(tmp_path / "orders.db", extra_tables=300)
    connect(roboscope)

    result = roboscope("observe", "--target", "orders-db")

    assert result.returncode == 0, result.stderr
    assert len(result.stdout) <= 1600
    lines = result.stdout.splitlines()
    assert lines[0] == "database orders-db  sqlite3  302 tables, 907 columns"
    assert lines[1] == "audit_000: id INTEGER, entry TEXT, created TEXT"
    shown = len(lines) - 3
    assert lines[-2] == f"... {302 - shown} more tables, see the full schema"
    full = json.loads((tmp_path / ".roboscope/observe/default.orders-db.json").read_text())
    assert len(full["tables"]) == 302
    assert full["tables"]["orders"][3] == ["status", "TEXT"]


def test_query_prints_a_few_rows_and_the_total_count(roboscope, tmp_path):
    make_db(tmp_path / "orders.db")
    connect(roboscope)

    result = roboscope("step", "Query", "SELECT id, amount, status FROM orders ORDER BY id")

    assert (result.returncode, result.stderr) == (0, "")
    assert result.stdout == (
        "PASS  300 rows, first 5 shown\n"
        "id | amount | status\n"
        "1 | 1.5 | open\n"
        "2 | 3.0 | open\n"
        "3 | 4.5 | open\n"
        "4 | 6.0 | open\n"
        "5 | 7.5 | open\n"
    )
    few = roboscope("step", "--json", "Query", "SELECT id, NULL AS note FROM orders WHERE id < 3")
    assert json.loads(few.stdout) == {
        "status": "PASS", "rows": 2, "columns": ["id", "note"], "first": [["1", None], ["2", None]]
    }  # fmt: skip
    none = roboscope("step", "Query", "SELECT * FROM orders WHERE id < 0")
    assert none.stdout == "PASS  0 rows\n"


def test_wide_and_long_values_are_cut(roboscope, tmp_path):
    make_db(tmp_path / "orders.db")
    connect(roboscope)
    columns = ", ".join(f"'{'x' * 100}' AS c{i}" for i in range(30))

    result = roboscope("step", "Query", f"SELECT {columns} FROM orders")

    lines = result.stdout.splitlines()
    assert result.returncode == 0, result.stderr
    assert all(len(line) <= 200 for line in lines)
    assert lines[2].startswith("x" * 39 + "… | x")


def test_writing_statement_on_a_read_only_target_is_refused(roboscope, tmp_path):
    make_db(tmp_path / "orders.db")
    connect(roboscope)

    for step in [
        ("Execute Sql String", "DELETE FROM orders"),
        ("Query", "delete from orders where id = 1"),
        ("Execute Sql String", "SELECT 1; DROP TABLE orders"),
        ("Row Count", "WITH d AS (DELETE FROM orders RETURNING id) SELECT * FROM d"),
        ("Delete All Rows From Table", "orders"),
        ("DatabaseLibrary.Execute Sql String", "INSERT INTO orders (id) VALUES (999)"),
        ("Execute Sql String", "sql_string=UPDATE orders SET status = 'x'"),
    ]:
        result = roboscope("step", *step)
        assert result.returncode == 2, step
        assert result.stderr.startswith("error: orders-db is read-only and "), step
        assert "Stop and ask the user" in result.stderr and "writes = true" in result.stderr
    assert count(tmp_path / "orders.db") == 300

    # A string read with backslash escapes hides nothing.
    hidden = roboscope("step", "Query", "SELECT E'\\''; DELETE FROM orders; -- '")
    assert hidden.returncode == 2 and "read-only" in hidden.stderr

    wrapped = roboscope("step", "Run Keyword And Return Status", "Execute Sql String", "x")
    assert wrapped.returncode == 2 and "steps of their own" in wrapped.stderr
    env_wrapped = roboscope("step", "Run Keyword", "%{KW}", "DELETE FROM orders")
    assert env_wrapped.returncode == 2 and "steps of their own" in env_wrapped.stderr

    # Reading statements run, also when they mention a write in a string or a comment.
    for sql in [
        "SELECT COUNT(*) FROM orders WHERE status <> 'deleted'",
        "-- delete later\nSELECT replace(status, 'o', '0') FROM orders",
    ]:
        assert roboscope("step", "Query", sql).returncode == 0, sql


def test_sql_whose_dialect_reading_is_unclear_counts_as_a_write(roboscope, tmp_path):
    """Postgres dollar quotes, MySQL `#` comments and `/*! */` executable comments read
    differently than the guard's literal stripping; on a read-only target they fail closed."""
    make_db(tmp_path / "orders.db")
    connect(roboscope)

    for sql in [
        "SELECT $a$ ' $a$; DELETE FROM orders; SELECT ' x",  # Postgres runs the DELETE
        "SELECT $$ ' $$; DELETE FROM orders; SELECT ' x",
        "SELECT 1 # '\nINTO OUTFILE '/tmp/x' -- '",  # MySQL: # comments out the quote
        "SELECT 1 /*!, (DELETE FROM orders) */",  # MySQL executes /*! ... */
        "WITH x AS (SELECT $é$'$é$), d AS (DELETE FROM orders RETURNING 1) SELECT 1 --'",
        "SELECT 1 --1 INTO OUTFILE '/tmp/p'",  # MySQL: 1 - -1, no comment
        "SELECT 1; SELECT 2",  # more than one statement
        "SELECT 'a'; SELECT 'b'",
    ]:
        result = roboscope("step", "Query", sql)
        assert result.returncode == 2 and "read-only" in result.stderr, sql
    assert count(tmp_path / "orders.db") == 300
    # One statement with a trailing semicolon, and a $1 parameter, still read.
    for sql in ["SELECT COUNT(*) FROM orders;", "SELECT '$1 #x' AS note -- a note\n"]:
        assert roboscope("step", "Query", sql).returncode == 0, sql

    # pymysql runs init_command= as SQL when it connects.
    (tmp_path / "targets.toml").write_text(
        DB_TARGET + '\n[my]\ntechnology = "database"\naddresses = ["db.test.local:3306"]\n'
    )
    init = roboscope(
        "step", "Connect To Database", "pymysql", "o", "u", "p", "db.test.local", "3306",
        "init_command=DELETE FROM orders",
    )  # fmt: skip
    assert init.returncode == 2 and "init_command=" in init.stderr


def test_with_write_permission_clean_up_statements_work(roboscope, tmp_path):
    make_db(tmp_path / "orders.db")
    (tmp_path / "targets.toml").write_text(DB_TARGET + "writes = true\n")
    connect(roboscope)

    result = roboscope("step", "Execute Sql String", "DELETE FROM orders WHERE id > 10")

    assert (result.returncode, result.stdout) == (0, "PASS\n")
    assert count(tmp_path / "orders.db") == 10
    listing = roboscope("targets").stdout
    assert listing == "orders-db  database  ?  ?  file:orders.db  writes allowed\n"

    # Writes stay inside the target: no statement opens another database.
    for sql in ["ATTACH DATABASE 'prod.db' AS p", "SELECT * FROM dblink('host=db.prod', 'x')"]:
        result = roboscope("step", "Execute Sql String", sql)
        assert result.returncode == 2 and "reaches a database" in result.stderr, sql
    assert roboscope("step", "Query", "SELECT 'attach me' AS note").returncode == 0


def test_a_write_reaching_a_read_only_connection_is_refused(roboscope, tmp_path):
    make_db(tmp_path / "orders.db")
    make_db(tmp_path / "scratch.db")
    (tmp_path / "targets.toml").write_text(
        DB_TARGET + '\n[scratch]\ntechnology = "database"\naddresses = ["file:scratch.db"]\n'
        "writes = true\n"
    )
    connect(roboscope)
    roboscope("step", "Connect To Database", "sqlite3", "scratch.db", "alias=scratch")

    refused = roboscope("step", "Execute Sql String", "DELETE FROM orders")
    assert refused.stderr.startswith("error: orders-db is read-only")
    allowed = roboscope("step", "Execute Sql String", "DELETE FROM orders", "alias=scratch")
    assert allowed.returncode == 0, allowed.stderr


def test_connect_only_to_a_database_target_address(roboscope, tmp_path):
    (tmp_path / "targets.toml").write_text(
        DB_TARGET + '\n[pg]\ntechnology = "database"\naddresses = ["db.test.local:5432"]\n'
        '\n[shop]\ntechnology = "web"\naddresses = ["shop.test.local"]\n'
    )
    for args in [
        ("sqlite3", "orders.db"),
        ("sqlite3", f"db_name={(tmp_path / 'orders.db').as_posix()}"),
        ("psycopg2", "orders", "u", "p", "db.test.local", "5432"),
        ("psycopg2", "db_name=orders", "db_host=db.test.local"),
        ("psycopg2", "orders", "u", "p", "db.test.local", "5432", "connect_timeout=5"),
    ]:
        result = roboscope("step", "Connect To Database", *args)
        assert result.returncode == 0, (args, result.stderr)

    for args, address in [
        (("psycopg2", "orders", "u", "p", "db.prod", "5432"), "db.prod:5432"),
        (("psycopg2", "orders", "u", "p", "db.test.local", "6543"), "db.test.local:6543"),
        (("psycopg2", "dbHost=db.prod"), "db.prod"),
        (("psycopg2", "orders"), "(no db_host)"),
        (("psycopg2", "orders", "u", "p", "shop.test.local"), "shop.test.local"),
        (("sqlite3", "prod.db"), "prod.db"),
    ]:
        result = roboscope("step", "Connect To Database", *args)
        assert result.returncode == 2, args
        # Either guard may refuse first; both name the address and stop the agent.
        assert result.stderr.startswith(f"error: {address} is not an"), (args, result.stderr)
        assert "Stop and ask the user" in result.stderr

    for step, reason in [
        (("Connect To Database", "sqlite3", "orders.db", "database=prod.db"), "database="),
        (
            ("Connect To Database", "pymysql", "o", "db_host=db.test.local", "read_default_file=x"),
            "=",
        ),
        (("Connect To Database", "config_file=prod.cfg"), "config file"),
        (("Connect To Database Using Custom Params", "sqlite3", "database='x'"), "hides"),
        (("Connect To Database Using Custom Connection String", "psycopg2", "x"), "hides"),
    ]:
        result = roboscope("step", *step)
        assert result.returncode == 2 and reason in result.stderr, step


def test_observe_names_a_missing_connection(roboscope):
    result = roboscope("observe", "--target", "orders-db")

    assert result.returncode == 2
    assert "no database connection to orders-db" in result.stderr
