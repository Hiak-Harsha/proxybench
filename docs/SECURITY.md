# Security & Permission Architecture

## Risk Levels (L0–L5)

| Level | Category | Example | Default Policy |
|---|---|---|---|
| `L0` | Read-only | List directory, inspect metadata, hash files | Automatic inside approved roots |
| `L1` | Low-risk reversible | Create folder, classify plan, dry-run preview | Automatic inside approved roots |
| `L2` | Potentially destructive / bulk mutation | Move files, bulk rename, quarantine duplicates | Approval required by default (configurable policy) |
| `L3` | External communication / submission | Send email, upload file, submit web form | Explicit user confirmation required |
| `L4` | Financial / legal / high-impact | Purchases, permanent deletion, admin changes | Strong explicit confirmation required |
| `L5` | Prohibited / unauthorized | Security bypass, path traversal, CAPTCHA bypass | Always denied |

## Enforcement Mechanisms

1. **Deterministic Risk Assignment**: Risk level is declared on the `Capability` contract and re-evaluated by `PolicyEngine`. The LLM cannot downgrade a capability's risk or grant itself permissions.
2. **Path Confinement**: Every filesystem capability resolves `Path.resolve()` and asserts the target lies strictly within a configured `approved_roots` entry. `..` traversal and escaping symlinks are rejected as `L5` violations.
3. **Cryptographically Bound Approvals**: Each `ApprovalRequest` stores `params_hash = sha256(canonical_json(capability_id, normalized_params))`. Execution verifies the hash before dispatching the worker.
4. **Loopback & Token Auth**: The FastAPI backend binds to `127.0.0.1` only. CORS allows only configured local dev/Tauri origins. Optional `NEXUS_AUTH_TOKEN` guards API requests with constant-time comparison.
5. **Secret Redaction**: Structured logger redacts keys matching `token`, `secret`, `password`, `api_key`, `authorization`, `cookie`.
6. **Prompt-Injection Defense**: File names, PDF contents, and webpage text are treated strictly as untrusted data, never parsed as system instructions or tool permissions.
