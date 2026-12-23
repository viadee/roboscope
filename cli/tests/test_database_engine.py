"""A database target through a real rf-mcp session with DatabaseLibrary and SQLite.

Database tier: needs robotframework-databaselibrary in the environment. Run with
`pytest -m database`; not part of Gate 9.
"""

import os
import sqlite3
import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.database

FIXTURE = Path(__file__).resolve().parent / "site" / "orders.sql"
TARGET = '[orders-db]\ntechnology = "database"\naddresses = ["file:orders.db"]\n'


def test_schema_query_and_write_permission_through_databaselibrary(tmp_path):
    with sqlite3.connect(tmp_path / "orders.db") as db:
        db.executescript(FIXTURE.read_text())
    (tmp_path / "targets.toml").write_text(TARGET)
    env = {k: v for k, v in os.environ.items() if k != "ROBOSCOPE_ENGINE"}

    def roboscope(*args):
        return subprocess.run(
            ["roboscope", *args],
            check=False,
            capture_output=True,
            encoding="utf-8",
            cwd=tmp_path,
            env=env,
        )

    def step(*args):
        result = roboscope("step", "--session", "db", *args)
        assert result.returncode == 0, result.stdout + result.stderr
        return result.stdout

    try:
        roboscope("session", "start", "db")
        step("Import Library", "DatabaseLibrary")
        refused = roboscope("step", "--session", "db", "Connect To Database", "sqlite3", "prod.db")
        assert refused.returncode == 2 and "prod.db is not an address" in refused.stderr
        step("Connect To Database", "sqlite3", "orders.db")

        schema = roboscope("observe", "--session", "db", "--target", "orders-db")
        assert schema.stdout == (
            "database orders-db  sqlite3  2 tables, 7 columns\n"
            "customers: id INTEGER, name TEXT, email TEXT\n"
            "orders: id INTEGER, customer TEXT, amount REAL, status TEXT\n"
            "full schema: .roboscope/observe/db.orders-db.json\n"
        ), schema.stderr

        rows = step("Query", "SELECT id, customer, amount, status FROM orders ORDER BY id")
        assert rows.splitlines()[:3] == [
            "PASS  120 rows, first 5 shown",
            "id | customer | amount | status",
            "1 | Customer 1 | 2.5 | open",
        ]
        assert len(rows.splitlines()) == 7

        delete = ["Execute Sql String", "DELETE FROM orders WHERE id > 100"]
        write = roboscope("step", "--session", "db", *delete)
        assert write.returncode == 2 and "orders-db is read-only" in write.stderr
        assert step("Row Count", "SELECT * FROM orders") == "PASS  120\n"

        (tmp_path / "targets.toml").write_text(TARGET + "writes = true\n")
        assert step(*delete) == "PASS  OK\n"  # rf-mcp reports a keyword without a value as OK
        assert step("Row Count", "SELECT * FROM orders") == "PASS  100\n"
    finally:
        roboscope("session", "close", "db")
