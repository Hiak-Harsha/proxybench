# ProxyBench

> *Codename / internal Python package: **NEXUS** (`nexus_api`)*  
> **AI decides what needs to be done; deterministic software components execute and verify it.**

ProxyBench is a local-first, desktop-first **AI automation workbench** for Windows (architected for cross-platform extension). It turns natural-language outcomes into typed, policy-gated execution plans across files, PDF intelligence, Playwright browsers, Windows UI Automation, and scheduled workflows — with persistent SQLite (WAL) checkpoints and verifiable evidence.

![CI](https://github.com/Hiak-Harsha/proxybench/actions/workflows/ci.yml/badge.svg)

---

## Interface Preview

### Overview & Live Telemetry
![ProxyBench Overview](docs/images/proxybench-overview.png)

### Command Center (Natural Language · Documents & PDFs · Browser Automation)
![ProxyBench Command Center](docs/images/proxybench-command.png)

### Registered Capabilities & AI Gateway
![ProxyBench Capabilities](docs/images/proxybench-capabilities.png)

---

## Core Design Principles

1. **Outcome-oriented:** Users describe *what* they want done, not click sequences.
2. **Deterministic execution:** LLMs generate typed `ExecutionPlan` graphs; deterministic Python workers execute and verify every side effect.
3. **Non-intrusive background execution:** Automation should never steal focus or interrupt foreground work. Priority order:
   1. Authorized HTTP API (silent, instant, zero popups)
   2. Headless Playwright browser (background, zero focus stealing)
   3. Background Windows UIA `InvokePattern` (`desktop.invoke_control`, no mouse hijacking)
   4. Foreground UI interaction only as an explicit last resort
4. **Local-first & privacy-safe:** File automation, PDF extraction, Playwright, task history, and local Ollama inference run completely offline without cloud APIs.
5. **Security-first (`L0`–`L5`):** Canonical root path confinement, SHA-256 parameter-bound approvals, Windows DPAPI credential vault, prompt-injection scanning, and secret-redacted structured logs.
6. **Durable & recoverable:** SQLite (WAL) state machine with pre/post-step checkpoints, idempotency keys, cancellation, and startup crash recovery.

---

## Architecture

```mermaid
flowchart TB
    UI["Desktop UI (React + TypeScript + Vite)<br/>apps/desktop"]
    Host["Tauri 2 / Rust Host<br/>(Lifecycle, Scoped IPC, Icons)"]
    API["FastAPI Loopback Service (127.0.0.1:8765)<br/>services/api"]
    Plan["Hybrid Planner<br/>(Deterministic + Ollama / Optional Cloud)"]
    Policy["Policy Engine (L0–L5)<br/>+ Path Confinement + SHA-256 Approvals"]
    Exec["Durable Execution Coordinator<br/>(Checkpoints, Idempotency, Recovery)"]
    Verify["Verification Engine<br/>(SHA-256, File/PDF/Screenshot Checks)"]
    DB[("SQLite (WAL) + DPAPI Vault")]

    UI <-->|"REST + SSE"| API
    Host -->|"Manages"| API
    API --> Plan
    Plan --> Policy
    Policy --> Exec
    Exec --> Verify
    Exec --> DB
    Verify --> DB
```

---

## Implemented Capabilities (20 Registered Workers)

| Domain | Capability ID | Risk | Description |
|---|---|---|---|
| **Files** | `files.discover` | `L0` | Read-only file discovery inside approved root directories |
| **Files** | `files.classify_plan` | `L1` | Word-boundary subject classification & dry-run move preview |
| **Files** | `files.organize_move` | `L2` | Collision-safe folder creation & move with SHA-256 verification |
| **Files** | `files.find_duplicates` | `L0` | Content-based SHA-256 duplicate scan & JSON report artifact |
| **Files** | `files.bulk_rename` | `L2` | Sequential slug renaming with collision protection & verification |
| **Documents** | `docs.extract_summary` | `L0` | PyMuPDF multi-page text, metadata, OCR-needed flag & confidence → `.json` + `.md` |
| **Documents** | `docs.extract_tables` | `L0` | PyMuPDF table extraction (`find_tables()`) → verified `.csv` & formatted `.xlsx` |
| **Browser** | `browser.inspect_page` | `L0` | Headless Playwright page inspection, CAPTCHA-gate detection & PNG screenshot |
| **Browser** | `browser.download_files` | `L2` | Download matching links into approved root with SHA-256 verification |
| **Browser** | `browser.fill_form_draft` | `L3` | Semantic form filling (draft mode only — never auto-submits) + screenshot |
| **Desktop** | `desktop.list_windows` | `L0` | Enumerate visible & UWP `ApplicationFrameWindow` windows via Windows UIA |
| **Desktop** | `desktop.inspect_window` | `L0` | Read-only accessible child control inspection via Windows UIA |
| **Desktop** | `desktop.invoke_control` | `L2` | Non-intrusive background control trigger via UIA `InvokePattern` (no focus stolen) |
| **Desktop** | `desktop.confirm_save_dialog` | `L2` | Instant background Win32 `BM_CLICK` confirmation for `#32770` `Save As` dialogs |
| **Universal** | `files.read_text` | `L0` | Read text, code, JSON, CSV, or logs inside approved roots |
| **Universal** | `files.write_text` | `L2` | Create/overwrite files with content verification inside approved roots |
| **Universal** | `http.request` | `L0` | Call authorized `http://`/`https://` REST APIs (integration-first) |
| **Universal** | `system.run_command` | `L2` | Controlled `argv` execution (`shell=False`), timeout & destructive-command blocklist |
| **Universal** | `browser.run_steps` | `L2` | Multi-step headless Playwright sequences (`goto`, `click`, `fill`, `extract_text`, `screenshot`) |
| **Connectors** | `github.repo_info` | `L0` | GitHub REST API connector (`GET /api/v1/connectors`, optional DPAPI token) |

## Verification & Benchmark Evidence

- **20-Task Automation Benchmark** ([`docs/BENCHMARK_RESULTS.md`](docs/BENCHMARK_RESULTS.md)): **20/20 (100.0%)**, avg latency **597.9 ms**
- **Automated Tests (`.\scripts\test.ps1`):** `ruff` clean · **26/26 `pytest` passed** · `tsc --noEmit` 0 errors · `vite build` clean
- **Alembic Migrations:** `alembic upgrade head` verified on fresh SQLite (`cf2bdb52fffc_initial_schema.py`)
- **Tauri 2 Native Host (`cargo check` with MSVC `link.exe`):** Compiled cleanly (`Finished dev profile in 2.25s`, 0 errors)

---

## What Else Is Built In

- **Provider-Neutral AI Gateway** (`intelligence/gateway.py`): Local **Ollama** default (`llama3.2:latest`), optional OpenAI-compatible cloud fallback gated by `allow_cloud_ai=true` + vault credential, persistent `AIUsageRecord` telemetry.
- **Windows DPAPI Credential Vault** (`security/credentials.py`): Encrypts secrets under `CurrentUser` scope; raw secrets never appear in SQLite task rows, logs, or API responses.
- **Prompt-Injection Scanner** (`security/injection.py`): Detects override/exfiltration/shell patterns inside untrusted PDFs, webpages, and filenames and wraps them in `<untrusted_data>` boundaries.
- **Scheduled Automations** (`scheduling/service.py`): Durable **APScheduler** background jobs persisted in SQLite `scheduled_tasks` with the **Schedules** UI view.
- **Workflow Library**: Save completed tasks as reusable recipes, toggle enable/disable, and rerun on new directories.
- **Audit Export**: `GET /api/v1/audit/export` returns secret-redacted task and approval history.

---

## Quick Start (Windows PowerShell)

```powershell
# 1. Verify prerequisites (git, node, npm, python, rustc/cargo, ollama)
.\scripts\doctor.ps1

# 2. Create Python .venv, install dependencies, and install npm workspace
.\scripts\setup.ps1

# 3. Run FastAPI backend (127.0.0.1:8765) + Desktop UI (localhost:1420)
.\scripts\dev.ps1

# 4. Run full verification suite (ruff, pytest, tsc, vite build)
.\scripts\test.ps1

# 5. Build frontend bundle (+ Tauri installer when MSVC Build Tools is ready)
.\scripts\build.ps1
```

First run:
1. Open **`http://localhost:1420`**.
2. Go to **Settings → Approved Root Directories** and add a folder ProxyBench is allowed to touch.
3. Submit a task in **Command** (or press **`Ctrl+K`** / **`⌘K`** for the command palette).

---

## Honest Current Scope vs Roadmap

- **Works end-to-end inside ProxyBench today:** All 13 registered capabilities above, approval gating, verification artifacts/screenshots, workflow save/rerun, recurring schedules, DPAPI vault, and local Ollama routing.
- **Next roadmap milestones:**
  - Autonomous multi-step UIA agent loop (so ProxyBench itself can navigate multi-pane unfamiliar native desktop apps dynamically without a human or external coding agent bridging the steps)
  - Local Tesseract OCR extraction for scanned image-only PDFs (detection & flagging already implemented)
  - Native Windows Tauri `.exe`/installer verification once Visual Studio 2022 C++ Build Tools finishes setup
  - Isolated virtual-desktop runner for legacy desktop apps that force foreground `Save As` dialogs

---

## Documentation

Full architectural records live in [`docs/`](docs/):
- [PRODUCT_SPEC.md](docs/PRODUCT_SPEC.md) · [ARCHITECTURE.md](docs/ARCHITECTURE.md) · [TECHNOLOGY_DECISIONS.md](docs/TECHNOLOGY_DECISIONS.md)
- [SECURITY.md](docs/SECURITY.md) · [DATA_MODEL.md](docs/DATA_MODEL.md) · [EXECUTION_ENGINE.md](docs/EXECUTION_ENGINE.md)
- [AI_ROUTING.md](docs/AI_ROUTING.md) · [API_CONTRACTS.md](docs/API_CONTRACTS.md) · [TEST_STRATEGY.md](docs/TEST_STRATEGY.md)
- [IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md) · [PROGRESS.md](docs/PROGRESS.md) · [KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md)

## License

[MIT](LICENSE)
