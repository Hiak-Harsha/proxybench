---
name: architecture-review
description: Checklist for reviewing module boundaries, dependency direction, and local/cloud separation in NEXUS.
---

# Architecture Review Checklist

- [ ] Does the change respect the modular monolith boundaries in `.agents/rules/architecture.md`?
- [ ] Are AI reasoning components cleanly decoupled from deterministic execution workers?
- [ ] Are new capabilities registered via `CapabilityRegistry` with full Pydantic schemas, risk level, timeout, idempotency behavior, and verification method?
- [ ] Does local execution continue to work when internet access and cloud AI are unavailable?
- [ ] Are unnecessary dependencies or distributed infrastructure avoided?
- [ ] Are architecture trade-offs recorded in `docs/TECHNOLOGY_DECISIONS.md`?
