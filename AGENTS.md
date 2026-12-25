# NEXUS — Agent Engineering Instructions

NEXUS is a local-first, desktop-first **Universal AI Automation Environment** built with Tauri 2 + React + TypeScript (`apps/desktop`) and Python + FastAPI + SQLite (`services/api`).

## Architectural Invariant

**The AI decides what needs to be done; deterministic software components execute and verify it.**

- Never allow an LLM to bypass the policy engine or execute arbitrary shell commands.
- Every significant operation must produce verifiable evidence before being marked `COMPLETED`.
- Persist task and step state before and after side effects so interrupted tasks can resume safely without repeating completed operations.
- **Non-intrusive background execution:** Prefer headless/API/background adapters (HTTP APIs, Playwright headless, UIA `InvokePattern` / Win32 background messages) over `set_focus()` / `click_input()` / popups so automation never interrupts the user's foreground work.

## Required Rules

Read the relevant rules in `.agents/rules/` before modifying code:

- [architecture.md](.agents/rules/architecture.md) — module boundaries, dependency direction, local/cloud isolation
- [coding-standards.md](.agents/rules/coding-standards.md) — Python 3.12+/TypeScript/Rust conventions and error handling
- [security.md](.agents/rules/security.md) — risk levels (L0–L5), path confinement, secret handling, prompt-injection defense
- [testing.md](.agents/rules/testing.md) — unit/integration/e2e/security testing expectations
- [frontend-quality.md](.agents/rules/frontend-quality.md) — design system, accessibility, no dead/mock controls

## Skills

Reusable checklists live under `.agents/skills/`:

- `architecture-review`
- `implementation`
- `test-engineering`
- `security-review`
- `release-engineering`

## Verification Rule

Never claim a feature is complete until its backend logic, UI wiring, and automated checks have been run and verified with direct tool output. Keep `docs/PROGRESS.md` accurate.

## Repository Governance

- Root `package.json` is the npm workspace coordinator (`apps/desktop`), with a single root `package-lock.json`.
- `services/api` manages Python dependencies independently (`.venv` / `pyproject.toml`, compatible with `uv.lock`).
- Runtime data, SQLite databases, logs, and credentials must live outside the installed program directory (user app-data dir or configured runtime dir, never committed).
