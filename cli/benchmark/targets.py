"""The benchmark's two fixture targets: stdlib-only servers on 127.0.0.1.

    python targets.py shop --port 8701 --db shop.db [--defect order|cancel|login]
    python targets.py calc --port 8702 [--defect loan|cart]

shop: login, orders list with a Cancel button per row, new-order form; orders live in the
SQLite file --db (created if missing). The password is $SHOP_PASSWORD, user "clerk".
calc: a loan calculator and a catalog of identical "Add to cart" buttons with a cart badge
in shadow DOM. --defect breaks the behaviour of the process of that name and nothing else.
"""

import argparse
import html
import os
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

PRICE = 9.5
SCHEMA = """CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY, customer TEXT NOT NULL, quantity INTEGER NOT NULL,
    amount REAL NOT NULL, status TEXT NOT NULL DEFAULT 'open')"""


def page(title, body):
    return f"<!doctype html><title>{title}</title><h1>{title}</h1>{body}".encode()


def shop(db, defect):
    class Shop(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/login":
                return self.send(page("Sign in", LOGIN))
            if not self.signed_in():
                return self.redirect("/login")
            if self.path in ("/", "/orders"):
                with sqlite3.connect(db) as c:
                    rows = c.execute("SELECT id, customer, quantity, amount, status FROM orders")
                    rows = "".join(order_row(*r) for r in rows)
                head = "<tr><th>No.</th><th>Customer</th><th>Qty</th><th>Amount</th><th>Status</th><th></th></tr>"
                body = f'<a href="/orders/new">New order</a><table>{head}{rows}</table>'
                return self.send(page("Orders", body))
            if self.path == "/orders/new":
                return self.send(page("New order", NEW_ORDER))
            self.send(page("Not found", ""), 404)

        def do_POST(self):
            form = {k: v[0] for k, v in parse_qs(self.read_body()).items()}
            if self.path == "/login":
                ok = form.get("user") == "clerk" and form.get("password") == password()
                if ok or defect == "login":
                    return self.redirect("/orders", cookie="session=clerk")
                return self.send(page("Sign in", "<p>Invalid credentials</p>" + LOGIN))
            if not self.signed_in():
                return self.redirect("/login")
            if self.path == "/orders":
                quantity = int(form.get("quantity") or 1)
                stored = 1 if defect == "order" else quantity  # the page still shows the input
                with sqlite3.connect(db) as c:
                    cur = c.execute(
                        "INSERT INTO orders (customer, quantity, amount) VALUES (?, ?, ?)",
                        (form.get("customer", ""), stored, stored * PRICE),
                    )
                text = f"Order {cur.lastrowid} saved: {quantity} x {PRICE:.2f}"
                return self.send(page("Order saved", f"<p>{html.escape(text)}</p>{BACK}"))
            if self.path.startswith("/orders/") and self.path.endswith("/cancel"):
                if defect != "cancel":
                    with sqlite3.connect(db) as c:
                        c.execute(
                            "UPDATE orders SET status = 'cancelled' WHERE id = ?",
                            (self.path.split("/")[2],),
                        )
                return self.send(page("Order cancelled", f"<p>Order cancelled</p>{BACK}"))
            self.send(page("Not found", ""), 404)

        def signed_in(self):
            return "session=clerk" in (self.headers.get("Cookie") or "")

        def read_body(self):
            return self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()

        def redirect(self, to, cookie=None):
            self.send_response(303)
            self.send_header("Location", to)
            if cookie:
                self.send_header("Set-Cookie", f"{cookie}; Path=/")
            self.end_headers()

        def send(self, body, status=200):
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    with sqlite3.connect(db) as c:
        c.execute(SCHEMA)
    return Shop


def password():
    return os.environ.get("SHOP_PASSWORD", "")


def order_row(id_, customer, quantity, amount, status):
    cancel = (
        f'<form method="post" action="/orders/{id_}/cancel"><button>Cancel</button></form>'
        if status == "open"
        else ""
    )
    cells = (id_, html.escape(customer), quantity, f"{amount:.2f}", status)
    return "<tr>" + "".join(f"<td>{c}</td>" for c in cells) + f"<td>{cancel}</td></tr>"


LOGIN = """<form method="post" action="/login">
<label>User <input name="user"></label>
<label>Password <input name="password" type="password"></label>
<button>Sign in</button></form>"""
NEW_ORDER = f"""<form method="post" action="/orders">
<label>Customer <input name="customer"></label>
<label>Quantity <input name="quantity" type="number" min="1" value="1"></label>
<p>Unit price {PRICE:.2f}</p><button>Place order</button></form>"""
BACK = '<a href="/orders">Back to orders</a>'

PRODUCTS = ["Pencil", "Notebook", "Stapler", "Ruler", "Eraser", "Folder"] * 5  # 30 cards
LOAN_PAGE = """<!doctype html><title>Loan calculator</title><h1>Loan calculator</h1>
<a href="/catalog">Catalog</a>
<label>Amount <input id="amount" type="number"></label>
<label>Years <input id="years" type="number"></label>
<label>Interest rate % <input id="rate" type="number" step="0.01"></label>
<button onclick="calc()">Calculate</button>
<p>Monthly payment: <output id="payment"></output></p>
<script>
function calc() {
  const p = +amount.value, n = years.value * 12, r = BROKEN ? 0 : rate.value / 1200;
  const m = r ? p * r / (1 - Math.pow(1 + r, -n)) : p / n;
  payment.textContent = m.toFixed(2);
}
</script>"""
CATALOG_PAGE = """<!doctype html><title>Catalog</title><h1>Catalog</h1>
<cart-badge></cart-badge><div id="grid">CARDS</div>
<script>
customElements.define('cart-badge', class extends HTMLElement {
  connectedCallback() {
    this.attachShadow({mode: 'open'}).innerHTML =
      '<span role="status">Cart: <b id="count">0</b> items, <b id="total">0.00</b> EUR</span>';
  }
  add(price) {
    const s = this.shadowRoot, c = s.getElementById('count'), t = s.getElementById('total');
    c.textContent = +c.textContent + 1;
    t.textContent = (+t.textContent + (BROKEN ? CARDS0 : price)).toFixed(2);
  }
});
function add(price) { document.querySelector('cart-badge').add(price); }
</script>"""


def calc(defect):
    prices = [1.2 + i * 0.35 for i in range(len(PRODUCTS))]
    cards = "".join(
        f'<div class="card"><h2>{name}</h2><p>{price:.2f} EUR</p>'
        f'<button onclick="add({price:.2f})">Add to cart</button></div>'
        for name, price in zip(PRODUCTS, prices, strict=True)
    )
    pages = {
        "/": LOAN_PAGE.replace("BROKEN", str(defect == "loan").lower()),
        "/catalog": CATALOG_PAGE.replace("BROKEN", str(defect == "cart").lower())
        .replace("CARDS0", f"{prices[0]:.2f}")
        .replace("CARDS", cards),
    }

    class Calc(BaseHTTPRequestHandler):
        def do_GET(self):
            body = pages.get(self.path)
            self.send_response(200 if body else 404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write((body or "Not found").encode())

        def log_message(self, *args):
            pass

    return Calc


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("target", choices=["shop", "calc"])
    p.add_argument("--port", type=int, required=True)
    p.add_argument("--db", default="shop.db", help="shop only: the SQLite file")
    p.add_argument("--defect", help="the process whose behaviour to break")
    a = p.parse_args()
    handler = shop(a.db, a.defect) if a.target == "shop" else calc(a.defect)
    ThreadingHTTPServer(("127.0.0.1", a.port), handler).serve_forever()


if __name__ == "__main__":
    main()
