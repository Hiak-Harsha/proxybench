---
name: implementation
description: Step-by-step workflow for implementing a coherent vertical slice in NEXUS.
---

# Implementation Checklist

1. Inspect affected modules, contracts, and `.agents/rules/`.
2. Define or update Pydantic schemas and SQLAlchemy models first.
3. Implement deterministic service logic with explicit error classification.
4. Register capabilities and policy rules before exposing API routes.
5. Wire the FastAPI route and frontend service client to the real implementation.
6. Add unit, integration, and security tests covering success and failure paths.
7. Run verification commands and record observed results in `docs/PROGRESS.md`.
