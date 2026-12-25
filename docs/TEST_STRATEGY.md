# Test Strategy

1. **Unit tests (`tests/unit/`)**: State machine transitions, policy engine (L0–L5, path traversal, approval hash invalidation), planner parsing & deterministic fallback, file classifier.
2. **Integration tests (`tests/integration/`)**: End-to-end FastAPI + SQLite (WAL) vertical slices using real temporary directories and generated PDF/text fixtures:
   - Organize PDFs by subject (with approval gate → approve → execute → verify actual filesystem moves).
   - Detect duplicate files (SHA-256) and generate cleanup report.
   - Bulk rename files with safe collision handling.
   - Idempotency: duplicate task submission & re-execution do not repeat completed moves.
   - Cancellation: rejected approvals and cancel requests stop execution cleanly.
   - Restart recovery: simulated interrupted `RUNNING` task resumes from checkpoint without duplicating completed steps.
3. **Security tests (`tests/security/`)**: Path traversal (`../`), unapproved root access, L5 denial, tampered approval hash rejection, secret redaction in logs.
4. **Frontend checks**: `npm run typecheck:desktop`, `npm run build:desktop`, and `vitest` component/API smoke tests.
