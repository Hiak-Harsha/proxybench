# Implementation Plan & Roadmap

| Phase | Scope | Status |
|---|---|---|
| Phase 0 | Environment audit, git repo, `AGENTS.md`, `.agents/rules`, `.agents/skills`, docs | Complete |
| Phase 1 | Desktop UI shell (React + Vite + Tailwind) + Tauri 2 scaffold + FastAPI loopback backend | In Progress |
| Phase 2 | Core orchestration: typed plans, capability registry, policy engine (L0–L5), state machine, SQLite WAL, SSE | In Progress |
| Phase 3 | File automation vertical slice: discover, classify PDFs, duplicate detection, bulk rename, safe move, verify | In Progress |
| Phase 4 | Document intelligence: PyMuPDF text/table extraction, OCR flags, CSV/Excel reports | Complete (tested) |
| Phase 5 | Browser automation (Playwright Python: inspect, download w/ SHA-256, form draft) | Complete (tested) |
| Phase 6 | Full AI gateway (Ollama + OpenAI-compatible cloud fallback + privacy guardrails + usage tracking) | Complete (tested) |
| Phase 7 | Hardened recovery, audit export, DPAPI secret vault, prompt-injection scanner & tests | Complete (tested) |
| Phase 8 | Workflow learning & reuse | Partial (save/list/toggle/run wired) |
| Phase 9 | Windows desktop automation (UI Automation + pywinauto: list & inspect windows) | Complete |
| Phase 10 | Integrations, scheduling (APScheduler + SQLite + Schedules UI) | Complete (tested) |
| Phase 11 | Optional isolated cloud extensions | Planned |
| Phase 12 | Windows Tauri installer & release engineering | Rust host + icons + Cargo.lock complete; VS Build Tools finishing |
