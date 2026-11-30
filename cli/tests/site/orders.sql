-- Fixture database for the real-run tiers: built into a fresh SQLite file per test.
CREATE TABLE customers (id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT);
CREATE TABLE orders (
    id INTEGER PRIMARY KEY,
    customer TEXT NOT NULL,
    amount REAL,
    status TEXT DEFAULT 'open'
);
WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < 120)
INSERT INTO orders (customer, amount) SELECT 'Customer ' || i, i * 2.5 FROM n;
