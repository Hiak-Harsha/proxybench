# AI Routing & Gateway Design

## Strategy

NEXUS uses a provider-neutral `ModelGateway` that routes tasks to the lowest-cost reliable method:

| Task | Preferred Execution |
|---|---|
| File move / rename / duplicate hash | Deterministic local worker (no LLM) |
| Basic intent & folder planning | Local Ollama (`llama3.2:latest`) with deterministic rule fallback |
| PDF classification | Deterministic keyword/header rules, optionally enhanced by local model |
| Complex multi-step planning | Cloud model (only when `allow_cloud_ai=true` and user opts in) |
| Result verification | Deterministic filesystem/hash assertions |

## Privacy Rules

- `allow_cloud_ai` defaults to `false`.
- Local-only mode never sends filenames, file contents, or prompts outside `127.0.0.1`.
- When Ollama is unreachable or returns invalid JSON, the planner transparently falls back to the deterministic rule planner and records `planner_mode: "deterministic_fallback"`.
