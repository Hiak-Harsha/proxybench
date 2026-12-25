# ProxyBench 20-Task Automation Benchmark Results

- **Pass Rate:** **20/20 (100.0%)**
- **Average Latency:** **597.9 ms**

| # | Task | Result | Latency (ms) |
|---|---|---|---|
| 1 | Health endpoint & DB ready | PASS | 642.4 |
| 2 | Capabilities registry >= 19 | PASS | 10.5 |
| 3 | Connectors endpoint online | PASS | 7.8 |
| 4 | File discovery (L0) | PASS | 11.4 |
| 5 | Duplicate detection (SHA-256) | PASS | 169.9 |
| 6 | Task idempotency deduplication | PASS | 71.1 |
| 7 | PDF summary + corrupt PDF handling | PASS | 93.4 |
| 8 | PDF table extraction to CSV & XLSX | PASS | 3836.0 |
| 9 | Organize PDFs approval gate (pre-move) | PASS | 34.1 |
| 10 | Organize PDFs auto-approve + verify | PASS | 79.7 |
| 11 | Path traversal blocked | PASS | 1.0 |
| 12 | API denies outside approved root | PASS | 28.0 |
| 13 | DPAPI credential vault roundtrip | PASS | 26.7 |
| 14 | Prompt-injection scanner flags attack | PASS | 0.0 |
| 15 | Audit export endpoint redacted | PASS | 11.0 |
| 16 | AI providers & usage telemetry | PASS | 484.3 |
| 17 | Schedule create/list/delete | PASS | 25.4 |
| 18 | Workflow save/clone/version/export | PASS | 82.5 |
| 19 | Playwright inspect page (headless) | PASS | 3766.5 |
| 20 | Playwright download PDF + SHA-256 | PASS | 2575.3 |
