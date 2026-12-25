# Technology Decision Records (TDR)

| ID | Decision | Status | Rationale |
|---|---|---|---|
| TDR-001 | Modular monolith (`services/api`) instead of microservices | Accepted | Eliminates distributed failure modes and IPC overhead for a local-first desktop app. |
| TDR-002 | Tauri 2 + React + TypeScript + Vite (`apps/desktop`) | Accepted | Low memory footprint using system WebView2 (`159.0.4402.78`), strong capability-based security model. |
| TDR-003 | Root `package.json` as npm workspace coordinator | Accepted | Avoids competing `package-lock.json` files across frontend workspaces. |
| TDR-004 | FastAPI + Pydantic v2 + SQLAlchemy 2 + SQLite (WAL) | Accepted | Strict typed schemas, async SSE support, durable local persistence with WAL concurrency. |
| TDR-005 | Provider-neutral AI Gateway defaulting to local Ollama | Accepted | Verified `ollama 0.40.22` with `llama3.2:latest` available locally; zero vendor lock-in and offline-capable. |
| TDR-006 | Deterministic rule-based planner fallback alongside LLM planner | Accepted | Guarantees predictable, offline, testable plans even when Ollama is stopped or returns malformed JSON. |
| TDR-007 | SHA-256 bound approval records | Accepted | Ties user approval to exact `(capability_id, target, normalized_params)` so parameter drift invalidates approval. |
| TDR-008 | Server-Sent Events (SSE) for live task progress | Accepted | Simpler and more resilient than WebSockets for unidirectional backend→UI event streaming. |
| TDR-009 | Local `.venv` now, `uv`-compatible `pyproject.toml` | Accepted | `uv` is not pre-installed globally; avoids unrequested global installs while remaining fully `uv`-ready. |
