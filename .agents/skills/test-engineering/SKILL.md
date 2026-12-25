---
name: test-engineering
description: Guidelines for writing deterministic, high-signal tests across NEXUS.
---

# Test Engineering Checklist

- [ ] Uses isolated `tmp_path` fixtures instead of touching user directories.
- [ ] Verifies actual side effects (files moved, hashes checked, DB rows persisted).
- [ ] Covers invalid inputs, missing resources, and partial failure recovery.
- [ ] Tests idempotency (re-running the same step key does not duplicate side effects).
- [ ] Tests cancellation and restart recovery from persisted checkpoints.
- [ ] Tests security boundaries (path traversal, unapproved roots, L5 denials).
