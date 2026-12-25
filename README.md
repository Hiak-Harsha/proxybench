# ProxyBench

> *Codename / internal package: **NEXUS** (`nexus_api`)*  
> **AI decides what needs to be done; deterministic software components execute and verify it.**

ProxyBench is a safe, local-first desktop automation workbench built with **React + TypeScript + Vite + Tauri 2** (`apps/desktop`) and **Python + FastAPI + SQLAlchemy + SQLite (WAL)** (`services/api`).

## Capabilities Implemented

| Domain | Capability ID | Risk | Description |
|---|---|---|---|
| Files | `files.discover` | L0 | Read-only file discovery inside approved roots |
| Files | `files.classify_plan` | L1 | Word-boundary subject classification & dry-run move plan |
| Files | `files.organize_move` | L2 | Safe folder creation & move with SHA-256 verification |
| Files | `files.find_duplicates` | L0 | SHA-256 content-based duplicate scan & JSON report |
| Files | `files.bulk_rename` | L2 | Sequential slug renaming with collision protection |
| Documents | `docs.extract_summary` | L0 | PyMuPDF text/metadata/OCR-flag extraction → `.json` & `.md` |
| Documents | `docs.extract_tables` | L0 | PyMuPDF table detection → `.csv` & `.xlsx` |
| Browser | `browser.inspect_page` | L0 | Playwright page inspection + CAPTCHA gate detection + screenshot |
| Browser | `browser.download_files` | L2 | Download matching links into approved root + SHA-256 check |
| Browser | `browser.fill_form_draft` | L3 | Semantic form filling (draft only — never auto-submits) |
| Desktop | `desktop.list_windows` | L0 | Windows UI Automation visible window enumeration |
| Desktop | `desktop.inspect_window` | L0 | Windows UI Automation child control inspection |

## Security & Architecture

- **L0–L5 Policy Engine** (`services/api/src/nexus_api/policies/engine.py`)
- **Path Confinement** (`services/api/src/nexus_api/security/paths.py`) — blocks traversal & outside-root access
- **SHA-256 Parameter-Bound Approvals** (`services/api/src/nexus_api/security/approvals.py`)
- **Windows DPAPI Credential Vault** (`services/api/src/nexus_api/security/credentials.py`)
- **Prompt-Injection Scanner** (`services/api/src/nexus_api/security/injection.py`)
- **Durable Execution** (`services/api/src/nexus_api/execution/coordinator.py`) — SQLite WAL, checkpoints, idempotency keys, startup crash recovery
- **Provider-Neutral AI Gateway** (`services/api/src/nexus_api/intelligence/gateway.py`) — local Ollama default, optional OpenAI-compatible cloud fallback
- **Recurring Schedules** (`services/api/src/nexus_api/scheduling/service.py`) — APScheduler + SQLite persistence

## Quick Start (Windows PowerShell)

```powershell
.\scripts\doctor.ps1   # Verify prerequisites
.\scripts\setup.ps1    # Create Python .venv & install npm workspace
.\scripts\dev.ps1      # Launch FastAPI (127.0.0.1:8765) + UI (localhost:1420)
.\scripts\test.ps1     # Run ruff, pytest, tsc, and vite build
```

## Documentation

See [`docs/`](docs/) for the full specification, architecture diagram, security model, data model, technology decision records, implementation plan, and progress log.

## License

[MIT](LICENSE)
