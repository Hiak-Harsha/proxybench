# Execution Engine Design

## Task Lifecycle State Machine

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> UNDERSTANDING
    UNDERSTANDING --> PLANNING
    PLANNING --> POLICY_CHECK
    POLICY_CHECK --> AWAITING_APPROVAL: L2/L3/L4 step pending
    POLICY_CHECK --> READY: all steps allowed
    POLICY_CHECK --> FAILED: L5 prohibited
    AWAITING_APPROVAL --> READY: approved
    AWAITING_APPROVAL --> CANCELLED: rejected
    READY --> RUNNING
    RUNNING --> VERIFYING
    RUNNING --> CANCELLED: cancel requested
    RUNNING --> FAILED: unrecoverable error
    RUNNING --> NEEDS_INTERVENTION: ambiguous/manual action
    VERIFYING --> COMPLETED: all checks passed
    VERIFYING --> PARTIALLY_COMPLETED: subset verified
    VERIFYING --> FAILED: verification failed
```

## Durability & Idempotency

1. Every task and step carries a deterministic `idempotency_key`.
2. Before running a step, the coordinator checks if the step is already `COMPLETED` with a passing `VerificationResult` — if so, it skips re-execution and emits a `step_skipped_idempotent` event.
3. State transitions are validated against `ALLOWED_TASK_TRANSITIONS` and persisted immediately.
4. A `Checkpoint` row is written before and after side-effecting steps.
5. On process restart, `recover_interrupted_tasks()` locates tasks left in `RUNNING` or `VERIFYING`, marks them `READY` (or `NEEDS_INTERVENTION` if uncertain), and allows safe resumption from the last verified checkpoint without duplicating completed moves.
6. Cancellation checks a persisted task status flag before every step dispatch.
