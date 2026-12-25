# Testing Rules

1. Every significant module must have automated tests covering:
   - Happy path with real outcomes verified.
   - Invalid input / schema validation errors.
   - Failure paths (missing files, denied permissions, corrupted documents, timeouts).
   - Security boundaries (path traversal, unapproved roots, L5 denials, approval invalidation).
   - Resilience (idempotency keys preventing duplicate side effects, cancellation, restart recovery).
2. Use deterministic temporary directories (`tmp_path`) and generated fixtures — never mutate user home directories in tests.
3. Do not mock away the core behavior under test (e.g., file operations must execute on real temp files and verify real filesystem state).
4. Run relevant test suites and linters (`pytest`, `ruff`, `tsc`, `vitest`, `npm run build`) before declaring any phase complete.
