# Implementation Plan & Roadmap

| Phase | Scope | Status |
|---|---|---|
| Phase 0 | Environment audit, git repo, `AGENTS.md`, `.agents/rules`, `.agents/skills`, docs | Complete |
| Phase 1 | Desktop UI shell (React + Vite + Tailwind + portfolio design system) + Tauri 2 host + FastAPI loopback backend | Complete (tested) |
| Phase 2 | Core orchestration: typed plans, 20-capability registry, policy engine (L0–L5), state machine, SQLite WAL + Alembic, SSE | Complete (tested) |
| Phase 3 | File automation vertical slice: discover, classify PDFs, duplicate detection, bulk rename, safe move, verify | Complete (tested) |
| Phase 4 | Document intelligence: PyMuPDF text/table extraction, OCR flags + optional `pytesseract` hook, CSV/Excel reports | Complete (tested) |
| Phase 5 | Browser automation (Playwright Python: inspect, download w/ SHA-256, form draft, multi-step runner) | Complete (tested) |
| Phase 6 | Full AI gateway (Ollama + OpenAI-compatible cloud fallback + privacy guardrails + usage telemetry UI) | Complete (tested) |
| Phase 7 | Hardened recovery, audit export UI, DPAPI secret vault UI, prompt-injection scanner & tests | Complete (tested) |
| Phase 8 | Workflow learning & reuse (save/list/toggle/clone/export/versioning/`{{param}}` parameterization + UI) | Complete (tested) |
| Phase 9 | Windows desktop automation (UI Automation + pywinauto + background Win32 `Save As` confirmation) | Complete (tested) |
| Phase 10 | External connectors (`github.repo_info`), optional MCP tool adapter (`integrations/mcp.py`), APScheduler + UI | Complete (tested) |
| Phase 11 | Optional isolated cloud extensions & multi-machine workers | Planned |
| Phase 12 | Windows Tauri native app, system tray, `Ctrl+Shift+Space` hotkey, & NSIS/MSI installers | Complete (`NEXUS_0.1.0_x64_en-US.msi` + `NEXUS_0.1.0_x64-setup.exe`) |
