"""One session holds a web page and a database: act on the page, verify in the database.

Browser tier: needs robotframework-browser with `rfbrowser init chromium` and
robotframework-databaselibrary in the environment. Run with `pytest -m browser`;
not part of Gate 9.
"""

import os
import sqlite3
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

import pytest

pytestmark = pytest.mark.browser

FIXTURE = Path(__file__).resolve().parent / "site" / "orders.sql"
FORM = b"""<!doctype html><title>New order</title>
<form method="post" action="/order">
  <label>Customer <input name="customer"></label>
  <button>Place order</button>
</form>"""


def serve(db_path):
    """The fixture site: a form whose submission inserts an order into the database."""

    class Site(BaseHTTPRequestHandler):
        def do_GET(self):
            self._send(FORM)

        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"])).decode()
            customer = parse_qs(body)["customer"][0]
            with sqlite3.connect(db_path) as db:
                db.execute("INSERT INTO orders (customer, amount) VALUES (?, 9.5)", (customer,))
            self._send(b"<!doctype html><title>Saved</title><p>Order saved</p>")

        def _send(self, body):
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def test_trigger_on_the_site_and_verify_in_the_database_in_one_session(tmp_path):
    with sqlite3.connect(tmp_path / "orders.db") as db:
        db.executescript(FIXTURE.read_text())
    server = serve(tmp_path / "orders.db")
    site = f"127.0.0.1:{server.server_address[1]}"
    (tmp_path / "targets.toml").write_text(
        f'[shop]\ntechnology = "web"\naddresses = ["{site}"]\n\n'
        '[orders-db]\ntechnology = "database"\naddresses = ["file:orders.db"]\n'
    )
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
        result = roboscope("step", "--session", "both", *args)
        assert result.returncode == 0, result.stdout + result.stderr
        return result.stdout

    try:
        roboscope("session", "start", "both")
        step("Import Library", "Browser")
        step("Import Library", "DatabaseLibrary")
        step("New Browser", "chromium", "headless=True")
        step("New Page", f"http://{site}/")
        step("Connect To Database", "sqlite3", "orders.db")

        page = roboscope("observe", "--session", "both")
        assert page.returncode == 0, page.stderr
        textbox = next(line for line in page.stdout.splitlines() if "Customer" in line)
        assert 'button "Place order"' in page.stdout
        step("Fill Text", textbox.split("  ")[1], "Ada Lovelace")
        # Enter submits the form. `Click` waits for a stable element and times out in this
        # headless rf-mcp 0.36 session, also without roboscope in between.
        step("Press Keys", textbox.split("  ")[1], "Enter")
        step("Get Text", "body", "contains", "Order saved")

        rows = step("Query", "SELECT customer, amount FROM orders WHERE customer = 'Ada Lovelace'")
        assert rows == "PASS  1 row\ncustomer | amount\nAda Lovelace | 9.5\n"
        schema = roboscope("observe", "--session", "both", "--target", "orders-db")
        assert schema.stdout.startswith("database orders-db  sqlite3  2 tables"), schema.stderr
    finally:
        roboscope("session", "close", "both")
        server.shutdown()
        server.server_close()
