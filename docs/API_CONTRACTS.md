# API Contracts (`/api/v1`)

- `GET /api/v1/health` — Backend status, DB readiness, Ollama availability, active counts.
- `GET /api/v1/capabilities` — Registered automation capabilities with risk levels and schemas.
- `GET /api/v1/tasks` — List tasks with status filtering.
- `POST /api/v1/tasks` — Submit natural-language instruction (+ `root_path`, optional `auto_approve_l2`, optional `idempotency_key`). Plans, policy-checks, and either queues approval or executes.
- `GET /api/v1/tasks/{task_id}` — Full task detail including steps, approvals, verification results, checkpoints, and artifacts.
- `POST /api/v1/tasks/{task_id}/execute` — Execute or resume a `READY` / interrupted task.
- `POST /api/v1/tasks/{task_id}/cancel` — Request safe cancellation.
- `POST /api/v1/tasks/{task_id}/save-workflow` — Parameterize and save a completed task as a reusable workflow.
- `GET /api/v1/tasks/{task_id}/events` — Server-Sent Events (SSE) stream of task events.
- `GET /api/v1/approvals` — Pending and historical approval requests.
- `POST /api/v1/approvals/{approval_id}/decide` — Approve or reject a parameter-bound approval request.
- `GET /api/v1/workflows` / `POST /api/v1/workflows/{workflow_id}/run` / `PATCH /api/v1/workflows/{workflow_id}` / `DELETE /api/v1/workflows/{workflow_id}` — Workflow library CRUD & reuse.
- `GET /api/v1/settings` / `PATCH /api/v1/settings` — Approved roots, AI provider config, local-only flag.
- `GET /api/v1/ai/providers` — Provider health check (Ollama model discovery).
- `POST /api/v1/files/preview` — Safe read-only directory scan preview.
