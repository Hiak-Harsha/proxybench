---
name: security-review
description: Security audit checklist for permissions, path confinement, secrets, and prompt-injection safety.
---

# Security Review Checklist

- [ ] File operations verify canonical paths stay strictly inside `approved_roots`.
- [ ] Risk level (L0–L5) is assigned deterministically by capability/policy, never trusted from LLM output.
- [ ] Approvals are cryptographically bound (SHA-256) to capability ID + exact normalized parameters.
- [ ] No raw secrets or API keys appear in SQLite task rows, logs, LLM prompts, or frontend code.
- [ ] Untrusted text (PDFs, filenames, webpages) cannot elevate permissions or inject tool calls.
- [ ] Loopback binding (`127.0.0.1`) and strict CORS origins are enforced.
