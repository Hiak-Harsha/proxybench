from __future__ import annotations

from enum import StrEnum


class TaskStatus(StrEnum):
    RECEIVED = "RECEIVED"
    UNDERSTANDING = "UNDERSTANDING"
    PLANNING = "PLANNING"
    POLICY_CHECK = "POLICY_CHECK"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    READY = "READY"
    RUNNING = "RUNNING"
    VERIFYING = "VERIFYING"
    COMPLETED = "COMPLETED"
    PARTIALLY_COMPLETED = "PARTIALLY_COMPLETED"
    FAILED = "FAILED"
    NEEDS_INTERVENTION = "NEEDS_INTERVENTION"
    CANCELLED = "CANCELLED"


class StepStatus(StrEnum):
    PENDING = "PENDING"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    READY = "READY"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    SKIPPED = "SKIPPED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class RiskLevel(StrEnum):
    L0 = "L0"  # Read-only inside approved scope
    L1 = "L1"  # Low-risk reversible
    L2 = "L2"  # Potentially destructive / bulk mutation
    L3 = "L3"  # External communication / submission
    L4 = "L4"  # Financial / legal / high-impact
    L5 = "L5"  # Prohibited / unauthorized


class ApprovalStatus(StrEnum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    INVALIDATED = "INVALIDATED"


ALLOWED_TASK_TRANSITIONS: dict[TaskStatus, set[TaskStatus]] = {
    TaskStatus.RECEIVED: {TaskStatus.UNDERSTANDING, TaskStatus.FAILED, TaskStatus.CANCELLED},
    TaskStatus.UNDERSTANDING: {TaskStatus.PLANNING, TaskStatus.NEEDS_INTERVENTION, TaskStatus.FAILED, TaskStatus.CANCELLED},
    TaskStatus.PLANNING: {TaskStatus.POLICY_CHECK, TaskStatus.NEEDS_INTERVENTION, TaskStatus.FAILED, TaskStatus.CANCELLED},
    TaskStatus.POLICY_CHECK: {
        TaskStatus.AWAITING_APPROVAL,
        TaskStatus.READY,
        TaskStatus.FAILED,
        TaskStatus.CANCELLED,
    },
    TaskStatus.AWAITING_APPROVAL: {TaskStatus.READY, TaskStatus.CANCELLED, TaskStatus.FAILED},
    TaskStatus.READY: {TaskStatus.RUNNING, TaskStatus.CANCELLED, TaskStatus.FAILED},
    TaskStatus.RUNNING: {
        TaskStatus.VERIFYING,
        TaskStatus.READY,
        TaskStatus.NEEDS_INTERVENTION,
        TaskStatus.PARTIALLY_COMPLETED,
        TaskStatus.FAILED,
        TaskStatus.CANCELLED,
    },
    TaskStatus.VERIFYING: {
        TaskStatus.COMPLETED,
        TaskStatus.PARTIALLY_COMPLETED,
        TaskStatus.FAILED,
        TaskStatus.READY,
    },
    TaskStatus.COMPLETED: set(),
    TaskStatus.PARTIALLY_COMPLETED: {TaskStatus.READY, TaskStatus.CANCELLED},
    TaskStatus.FAILED: {TaskStatus.READY, TaskStatus.CANCELLED},
    TaskStatus.NEEDS_INTERVENTION: {TaskStatus.READY, TaskStatus.CANCELLED, TaskStatus.FAILED},
    TaskStatus.CANCELLED: set(),
}


def can_transition(current: TaskStatus, target: TaskStatus) -> bool:
    if current == target:
        return True
    return target in ALLOWED_TASK_TRANSITIONS.get(current, set())
