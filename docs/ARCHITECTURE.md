# NEXUS — System Architecture

## Overview

NEXUS is a **modular monolith** with a Tauri 2 desktop shell, a React/TypeScript frontend, and a loopback-bound Python/FastAPI orchestration service backed by SQLite (WAL).

```mermaid
flowchart TB
    subgraph Desktop["Desktop App (apps/desktop)"]
        UI["React + TypeScript + Vite<br/>(Dashboard, Command Center, Execution,<br/>Approvals, Workflows, History, Settings)"]
        Host["Tauri 2 / Rust Host<br/>(Lifecycle, Tray, Scoped IPC, Auth Token)"]
    end

    subgraph LocalAPI["Local Orchestration Service (services/api — 127.0.0.1 only)"]
        API["FastAPI REST + SSE (/api/v1)"]
        Orch["Orchestration & State Machine"]
        Plan["Intent Interpreter & Planner"]
        Policy["Policy Engine (L0–L5 + Root Confinement)"]
        Exec["Durable Execution Coordinator"]
        Verify["Verification Engine"]
        Recover["Recovery & Idempotency Controller"]
        Reg["Capability Registry"]
        Store["SQLAlchemy 2 + SQLite (WAL)"]
    end

    subgraph Adapters["Deterministic Capability Workers"]
        Files["File Engine (implemented)"]
        Docs["Document Engine (PyMuPDF / OCR)"]
        Browser["Browser Engine (Playwright — planned)"]
        DesktopAuto["Windows UIA (pywinauto — planned)"]
        Scripts["Restricted Scripts (planned)"]
    end

    subgraph AI["AI Gateway (Provider-Neutral)"]
        Ollama["Ollama Local (llama3.2:latest)"]
        Cloud["Cloud API Providers (optional, off by default)"]
    end

    UI <-->|"HTTP REST + SSE (loopback + token)"| API
    Host -->|"Starts / supervises"| API
    Host <-->|"Scoped IPC"| UI
    API --> Orch
    Orch --> Plan
    Orch --> Policy
    Orch --> Exec
    Exec --> Reg
    Reg --> Files
    Reg --> Docs
    Reg -.-> Browser
    Reg -.-> DesktopAuto
    Reg -.-> Scripts
    Exec --> Verify
    Exec --> Recover
    Plan --> Ollama
    Plan -.->|"Only if allow_cloud_ai=true"| Cloud
    Orch --> Store
    Exec --> Store
    Verify --> Store
    Policy --> Store
```

## Architecture Challenge & Corrections (Section 20 Step 3)

Before writing implementation code, we audited the proposed design against actual constraints:

1. **Is Tauri 2 appropriate?** Yes — lightweight native shell with WebView2 (already installed at `159.0.4402.78`). **Gap identified:** `rustc`/`cargo` and Visual Studio C++ Build Tools are not yet installed on this machine, so `apps/desktop/src-tauri` is scaffolded cleanly while the React/Vite UI runs directly in browser/preview mode against the live FastAPI backend until Rust/VS Build Tools are installed.
2. **Is the Python backend justified?** Yes — Playwright, PyMuPDF, OCR, pywinauto, and Pydantic v2 give the strongest automation and schema ecosystem. **Adjustment:** Python 3.14.3 is installed globally and `uv` is not yet installed; we use an isolated `.venv` inside `services/api` for immediate reproducibility without silent global installs, while keeping `pyproject.toml` fully `uv`-compatible.
3. **Is local/cloud separation sound?** Yes. `allow_cloud_ai` defaults to `false`. Every local capability operates offline. No cloud control plane is built prematurely.
4. **Is the execution model recoverable?** Yes, provided state transitions and checkpoints are committed **before and after** each side effect and idempotency keys deduplicate completed steps on resume. External filesystem moves cannot share an atomic DB transaction, so reconciliation checks actual destination file presence/hash when resuming uncertain steps.
5. **Are the proposed database models sufficient?** Yes. For the vertical slice we implement the normalized core (`tasks`, `task_steps`, `execution_attempts`, `execution_events`, `checkpoints`, `approval_requests`, `verification_results`, `workflows`, `user_settings`, `artifacts`) with foreign keys, indexes, and UTC timestamps.
6. **Are there unnecessary dependencies?** Avoided adding Redis, Kafka, Temporal, vector DBs, or microservices. Structured JSON logging works via Python stdlib + `structlog`; SQLite WAL handles local concurrency safely.
7. **Non-intrusive background execution (user-validated requirement):** Automation must NOT steal focus, hijack the mouse/keyboard, or flash popups while the user works. Priority order: (1) Official/authorized HTTP API, (2) Headless Playwright browser, (3) Background UIA `InvokePattern` / `PostMessage`, (4) Foreground mouse/keyboard strictly as a last-resort fallback when the user explicitly allows it (or inside an isolated virtual desktop).
