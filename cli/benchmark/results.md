# Benchmark results

Stage 3. Produced by `bench.py`; the full matrix (5 processes x 3 variants x 3 runs) has not run yet.

## Smoke cell, 2026-11-30

One cell to prove the driver: process `order`, variant `harness`, run 1, model claude-opus-5-5, commit 181d63d.

| process | variant | runs | tokens | s | USD | 3x green | defect caught |
|---|---|---|---|---|---|---|---|
| order | harness | 1 | 392423 | 101 | 0.34 | 1/1 | 1/1 |

Tokens: 28 input, 5586 output, 367719 cache read, 19090 cache creation; 18 turns. The produced suite (business test, `shop.resource`, locator and data files, `Origin: exploration`) checked the order in the database and failed under the defect with `1 != 3`.

## Read the numbers with these differences in mind

- The harness variant may call only `roboscope` in the shell; the other two may also call `robot` and `sqlite3`. Each variant gets one line naming its tooling; only the harness variant gets a skill text.
- The catalog page (30 near-identical "Add to cart" buttons, a cart badge in shadow DOM) is a case the harness's page digest is built for.
- The browser variant fetches `@playwright/mcp@latest` through npx at run time; pin it for comparable reruns.
