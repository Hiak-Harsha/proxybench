# Architecture Rules

1. **Modular monolith first**: Keep `services/api` as a single FastAPI application with clear internal module boundaries (`core`, `api`, `orchestration`, `planning`, `context`, `policies`, `execution`, `capabilities`, `automation`, `documents`, `intelligence`, `workflows`, `verification`, `recovery`, `persistence`, `events`, `security`, `observability`). Do not introduce microservices, Redis, Kafka, or Kubernetes without demonstrated need.
2. **AI decides; deterministic code executes and verifies**: The LLM produces typed plans (`ExecutionPlan`). Deterministic workers execute capabilities. Deterministic verifiers check real side effects.
3. **Dependency direction**:
   - `api` → `orchestration`, `persistence`, `capabilities`, `policies`
   - `orchestration` → `planning`, `policies`, `execution`, `verification`, `recovery`, `persistence`, `events`
   - `capabilities` / `automation/*` → `core`, `security` (never import from `api` or `orchestration`)
   - `intelligence` → provider-neutral interfaces (`core`); never execute tools directly.
4. **Local-first authority**: Local filesystem, browser, and desktop automation always run locally and must work without internet access or cloud AI. Cloud workers are strictly isolated future extensions.
5. **Typed contracts**: Use Pydantic v2 schemas as the single source of truth on the backend. Keep frontend TypeScript types synchronized with the OpenAPI contract.
6. **Extensibility**: Add new capabilities through `CapabilityRegistry` using the common `Capability` contract, not by hardcoding branches in the execution coordinator.
