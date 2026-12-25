from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from nexus_api.capabilities.base import CapabilityRegistry, ExecutionContext
from nexus_api.core.enums import ApprovalStatus, StepStatus, TaskStatus, can_transition
from nexus_api.core.logging import get_logger
from nexus_api.persistence.db import Database
from nexus_api.persistence.models import (
    ApprovalRequest,
    Artifact,
    Checkpoint,
    ExecutionAttempt,
    ExecutionEvent,
    Task,
    TaskStep,
    VerificationResult,
)
from nexus_api.planning.planner import TaskPlanner
from nexus_api.policies.engine import PolicyEngine
from nexus_api.security.approvals import compute_params_hash
from sqlalchemy import select
from sqlalchemy.orm import Session

logger = get_logger("execution")


def _utcnow() -> datetime:
    return datetime.now(UTC)


class ExecutionCoordinator:
    """Durable, stateful task orchestration & execution engine."""

    def __init__(
        self,
        db: Database,
        registry: CapabilityRegistry,
        planner: TaskPlanner,
        policy: PolicyEngine,
        artifacts_dir: Path,
    ) -> None:
        self.db = db
        self.registry = registry
        self.planner = planner
        self.policy = policy
        self.artifacts_dir = artifacts_dir

    def _emit(
        self,
        session: Session,
        task_id: str,
        event_type: str,
        message: str,
        *,
        step_id: str | None = None,
        level: str = "INFO",
        payload: dict[str, Any] | None = None,
    ) -> None:
        session.add(
            ExecutionEvent(
                task_id=task_id,
                step_id=step_id,
                event_type=event_type,
                level=level,
                message=message,
                payload_json=payload or {},
            )
        )

    def _transition(self, session: Session, task: Task, target: TaskStatus, reason: str = "") -> None:
        current = TaskStatus(task.status)
        if not can_transition(current, target):
            raise ValueError(f"Invalid task transition: {current.value} -> {target.value}")
        task.status = target.value
        task.updated_at = _utcnow()
        self._emit(
            session,
            task.id,
            "task_status_changed",
            reason or f"Task transitioned {current.value} -> {target.value}",
            payload={"from": current.value, "to": target.value},
        )

    def _checkpoint(
        self,
        session: Session,
        task_id: str,
        phase: str,
        state: dict[str, Any],
        step_id: str | None = None,
    ) -> None:
        session.add(
            Checkpoint(
                task_id=task_id,
                step_id=step_id,
                phase=phase,
                state_json=state,
            )
        )

    def create_and_plan_task(
        self,
        *,
        instruction: str,
        root_path: str,
        approved_roots: list[Path],
        auto_approve_l2: bool = False,
        use_llm: bool = False,
        idempotency_key: str | None = None,
        workflow_id: str | None = None,
    ) -> str:
        idem_key = idempotency_key or hashlib.sha256(
            f"{instruction.strip()}|{root_path.strip()}|{uuid.uuid4().hex}".encode()
        ).hexdigest()

        with self.db.session() as session:
            existing = session.scalar(select(Task).where(Task.idempotency_key == idem_key))
            if existing is not None:
                self._emit(session, existing.id, "task_deduplicated", "Returned existing task for idempotency key.")
                return existing.id

            task = Task(
                instruction=instruction.strip(),
                status=TaskStatus.RECEIVED.value,
                root_path=root_path.strip(),
                idempotency_key=idem_key,
                workflow_id=workflow_id,
            )
            session.add(task)
            session.flush()
            self._emit(session, task.id, "task_received", "Task instruction received.")

            self._transition(session, task, TaskStatus.UNDERSTANDING, "Interpreting user outcome.")
            self._transition(session, task, TaskStatus.PLANNING, "Generating typed execution plan.")

            plan = self.planner.plan(instruction, root_path, use_llm=use_llm)
            task.planner_mode = plan.planner_mode
            task.plan_json = plan.model_dump()

            self._transition(session, task, TaskStatus.POLICY_CHECK, "Evaluating permissions and risk levels.")

            pending_approval = False
            blocked_reason: str | None = None

            for step_spec in plan.steps:
                cap = self.registry.get(step_spec.capability_id)
                decision = self.policy.evaluate(
                    cap.spec,
                    step_spec.params,
                    approved_roots,
                    auto_approve_l2=auto_approve_l2,
                )
                step_idem = f"{task.id}:step:{step_spec.step_index}:{decision.params_hash[:16]}"
                step_status = StepStatus.READY.value
                if not decision.allowed:
                    step_status = StepStatus.FAILED.value
                    blocked_reason = decision.reason
                elif decision.requires_approval:
                    step_status = StepStatus.AWAITING_APPROVAL.value
                    pending_approval = True

                step = TaskStep(
                    task_id=task.id,
                    step_index=step_spec.step_index,
                    capability_id=step_spec.capability_id,
                    title=step_spec.title,
                    risk_level=decision.risk_level.value,
                    status=step_status,
                    idempotency_key=step_idem,
                    params_json=step_spec.params,
                    depends_on_json=[str(d) for d in step_spec.depends_on],
                    error_message=None if decision.allowed else decision.reason,
                    error_classification=None if decision.allowed else "policy_denied",
                )
                session.add(step)
                session.flush()

                if decision.allowed and decision.requires_approval:
                    ctx = ExecutionContext(
                        task_id=task.id,
                        step_id=step.id,
                        approved_roots=approved_roots,
                        artifacts_dir=self.artifacts_dir,
                    )
                    preview = cap.preview(step_spec.params, ctx)
                    session.add(
                        ApprovalRequest(
                            task_id=task.id,
                            step_id=step.id,
                            capability_id=cap.spec.id,
                            risk_level=decision.risk_level.value,
                            params_hash=decision.params_hash,
                            reason=decision.reason,
                            status=ApprovalStatus.PENDING.value,
                            preview_json=preview,
                        )
                    )
                    self._emit(
                        session,
                        task.id,
                        "approval_requested",
                        f"Approval required for '{step.title}' ({decision.risk_level.value}).",
                        step_id=step.id,
                        payload={"risk_level": decision.risk_level.value, "params_hash": decision.params_hash},
                    )

            if blocked_reason:
                task.error_message = blocked_reason
                self._transition(session, task, TaskStatus.FAILED, f"Blocked by policy: {blocked_reason}")
                return task.id

            if pending_approval:
                self._checkpoint(session, task.id, "awaiting_approval", {"step_count": len(plan.steps)})
                self._transition(session, task, TaskStatus.AWAITING_APPROVAL, "Waiting for user approval on gated steps.")
                return task.id

            self._checkpoint(session, task.id, "ready", {"step_count": len(plan.steps)})
            self._transition(session, task, TaskStatus.READY, "All steps passed policy check.")
            return task.id

    def decide_approval(self, approval_id: str, approved: bool, note: str | None = None) -> dict[str, Any]:
        with self.db.session() as session:
            req = session.get(ApprovalRequest, approval_id)
            if req is None:
                raise KeyError(f"Approval request not found: {approval_id}")
            if req.status != ApprovalStatus.PENDING.value:
                raise ValueError(f"Approval already decided: {req.status}")

            step = session.get(TaskStep, req.step_id)
            task = session.get(Task, req.task_id)
            if step is None or task is None:
                raise KeyError("Associated task or step not found.")

            # Verify parameter integrity before accepting approval
            current_hash = compute_params_hash(step.capability_id, step.params_json)
            if current_hash != req.params_hash:
                req.status = ApprovalStatus.INVALIDATED.value
                req.decided_at = _utcnow()
                req.decision_note = "Invalidated: step parameters changed since approval request."
                raise ValueError("Approval invalidated because step parameters changed.")

            req.decided_at = _utcnow()
            req.decision_note = note
            if approved:
                req.status = ApprovalStatus.APPROVED.value
                step.status = StepStatus.READY.value
                self._emit(
                    session,
                    task.id,
                    "approval_granted",
                    f"Approved '{step.title}'.",
                    step_id=step.id,
                    payload={"approval_id": req.id, "note": note},
                )
            else:
                req.status = ApprovalStatus.REJECTED.value
                step.status = StepStatus.CANCELLED.value
                self._emit(
                    session,
                    task.id,
                    "approval_rejected",
                    f"Rejected '{step.title}'.",
                    step_id=step.id,
                    level="WARNING",
                    payload={"approval_id": req.id, "note": note},
                )
                self._transition(session, task, TaskStatus.CANCELLED, "Cancelled by user approval rejection.")
                return {"task_id": task.id, "status": task.status, "approval_status": req.status}

            remaining = session.scalars(
                select(ApprovalRequest).where(
                    ApprovalRequest.task_id == task.id,
                    ApprovalRequest.status == ApprovalStatus.PENDING.value,
                )
            ).all()
            if not remaining and task.status == TaskStatus.AWAITING_APPROVAL.value:
                self._transition(session, task, TaskStatus.READY, "All required approvals granted.")

            return {"task_id": task.id, "status": task.status, "approval_status": req.status}

    def execute_task(self, task_id: str, approved_roots: list[Path]) -> dict[str, Any]:
        with self.db.session() as session:
            task = session.get(Task, task_id)
            if task is None:
                raise KeyError(f"Task not found: {task_id}")
            if task.status in {TaskStatus.COMPLETED.value, TaskStatus.CANCELLED.value}:
                return {"task_id": task.id, "status": task.status}
            if task.status == TaskStatus.AWAITING_APPROVAL.value:
                raise ValueError("Task is awaiting user approval and cannot execute yet.")

            self._transition(session, task, TaskStatus.RUNNING, "Dispatching deterministic capability workers.")
            steps = list(task.steps)

        prior_outputs: dict[str, dict[str, Any]] = {}
        completed_steps = 0
        failed_steps = 0
        summaries: list[str] = []

        for step_snapshot in steps:
            with self.db.session() as session:
                task = session.get(Task, task_id)
                step = session.get(TaskStep, step_snapshot.id)
                if task is None or step is None:
                    break
                if task.status == TaskStatus.CANCELLED.value:
                    self._emit(session, task_id, "execution_cancelled", "Stopped before next step due to cancellation.")
                    break

                # Idempotency check: skip steps already completed & verified
                if step.status == StepStatus.COMPLETED.value:
                    prior_outputs[str(step.step_index)] = dict(step.output_json or {})
                    completed_steps += 1
                    self._emit(
                        session,
                        task_id,
                        "step_skipped_idempotent",
                        f"Skipped already completed step '{step.title}'.",
                        step_id=step.id,
                    )
                    continue

                # Ensure any approval-gated step has a valid matching approval if not auto-approved
                if step.status == StepStatus.AWAITING_APPROVAL.value:
                    self._transition(session, task, TaskStatus.NEEDS_INTERVENTION, "Step still awaits approval.")
                    return {"task_id": task_id, "status": TaskStatus.NEEDS_INTERVENTION.value}

                cap = self.registry.get(step.capability_id)
                step.status = StepStatus.RUNNING.value
                step.started_at = _utcnow()
                attempt_no = len(step.attempts) + 1
                attempt = ExecutionAttempt(step_id=step.id, attempt_number=attempt_no, status="RUNNING")
                session.add(attempt)
                session.flush()
                self._checkpoint(
                    session,
                    task_id,
                    "before_step",
                    {"step_index": step.step_index, "capability_id": step.capability_id},
                    step_id=step.id,
                )
                self._emit(
                    session,
                    task_id,
                    "step_started",
                    f"Executing '{step.title}' ({cap.spec.id}).",
                    step_id=step.id,
                )
                step_params = dict(step.params_json)
                attempt_id = attempt.id
                step_id = step.id
                step_index = step.step_index

            # Execute deterministic worker outside open write transaction
            ctx = ExecutionContext(
                task_id=task_id,
                step_id=step_id,
                approved_roots=approved_roots,
                artifacts_dir=self.artifacts_dir,
                prior_outputs=prior_outputs,
            )
            try:
                result = cap.execute(step_params, ctx)
                verification = cap.verify(step_params, result, ctx)
            except Exception as exc:
                with self.db.session() as session:
                    step = session.get(TaskStep, step_id)
                    attempt = session.get(ExecutionAttempt, attempt_id)
                    task = session.get(Task, task_id)
                    if step:
                        step.status = StepStatus.FAILED.value
                        step.error_classification = type(exc).__name__
                        step.error_message = str(exc)
                        step.finished_at = _utcnow()
                    if attempt:
                        attempt.status = "FAILED"
                        attempt.error_message = str(exc)
                        attempt.finished_at = _utcnow()
                    if task:
                        task.error_message = str(exc)
                        self._emit(
                            session,
                            task_id,
                            "step_failed",
                            f"Step failed: {exc}",
                            step_id=step_id,
                            level="ERROR",
                        )
                failed_steps += 1
                break

            with self.db.session() as session:
                step = session.get(TaskStep, step_id)
                attempt = session.get(ExecutionAttempt, attempt_id)
                if step:
                    step.output_json = result.output
                    step.finished_at = _utcnow()
                    step.status = StepStatus.COMPLETED.value if verification.passed else StepStatus.FAILED.value
                    if not verification.passed:
                        step.error_classification = "verification_failed"
                        step.error_message = "Verification check failed."
                if attempt:
                    attempt.status = "COMPLETED" if verification.passed else "FAILED"
                    attempt.finished_at = _utcnow()

                session.add(
                    VerificationResult(
                        task_id=task_id,
                        step_id=step_id,
                        verifier=verification.verifier,
                        passed=verification.passed,
                        evidence_json=verification.evidence,
                    )
                )
                for art in result.artifacts:
                    session.add(
                        Artifact(
                            task_id=task_id,
                            name=art["name"],
                            kind=art["kind"],
                            path=art["path"],
                        )
                    )
                self._checkpoint(
                    session,
                    task_id,
                    "after_step",
                    {"step_index": step_index, "verified": verification.passed},
                    step_id=step_id,
                )
                self._emit(
                    session,
                    task_id,
                    "step_verified" if verification.passed else "step_verification_failed",
                    result.summary or f"Verification {'passed' if verification.passed else 'failed'} for {cap.spec.id}.",
                    step_id=step_id,
                    level="INFO" if verification.passed else "ERROR",
                    payload=verification.evidence,
                )

            if verification.passed:
                prior_outputs[str(step_index)] = dict(result.output)
                completed_steps += 1
                if result.summary:
                    summaries.append(result.summary)
            else:
                failed_steps += 1
                break

        with self.db.session() as session:
            task = session.get(Task, task_id)
            if task is None:
                return {"task_id": task_id, "status": "UNKNOWN"}
            if task.status == TaskStatus.CANCELLED.value:
                return {"task_id": task_id, "status": task.status}

            self._transition(session, task, TaskStatus.VERIFYING, "Aggregating step verification evidence.")
            task.summary_json = {
                "completed_steps": completed_steps,
                "failed_steps": failed_steps,
                "total_steps": len(steps),
                "highlights": summaries,
            }
            if failed_steps == 0 and completed_steps == len(steps):
                self._transition(session, task, TaskStatus.COMPLETED, "All steps executed and verified.")
            elif completed_steps > 0 and failed_steps > 0:
                self._transition(session, task, TaskStatus.PARTIALLY_COMPLETED, "Some steps succeeded before a failure.")
            else:
                self._transition(session, task, TaskStatus.FAILED, task.error_message or "Task execution failed.")
            return {"task_id": task.id, "status": task.status, "summary": task.summary_json}

    def cancel_task(self, task_id: str) -> dict[str, Any]:
        with self.db.session() as session:
            task = session.get(Task, task_id)
            if task is None:
                raise KeyError(f"Task not found: {task_id}")
            if task.status in {TaskStatus.COMPLETED.value, TaskStatus.CANCELLED.value}:
                return {"task_id": task.id, "status": task.status}
            for step in task.steps:
                if step.status in {StepStatus.PENDING.value, StepStatus.READY.value, StepStatus.AWAITING_APPROVAL.value}:
                    step.status = StepStatus.CANCELLED.value
            for req in task.approvals:
                if req.status == ApprovalStatus.PENDING.value:
                    req.status = ApprovalStatus.REJECTED.value
                    req.decided_at = _utcnow()
                    req.decision_note = "Task cancelled by user."
            self._transition(session, task, TaskStatus.CANCELLED, "Task cancelled by user.")
            return {"task_id": task.id, "status": task.status}

    def recover_interrupted_tasks(self) -> list[str]:
        """Reset tasks left mid-flight after crash/restart so they can resume idempotently."""
        recovered: list[str] = []
        with self.db.session() as session:
            in_flight = session.scalars(
                select(Task).where(Task.status.in_([TaskStatus.RUNNING.value, TaskStatus.VERIFYING.value]))
            ).all()
            for task in in_flight:
                for step in task.steps:
                    if step.status == StepStatus.RUNNING.value:
                        step.status = StepStatus.READY.value
                self._checkpoint(session, task.id, "recovered_on_startup", {"previous_status": task.status})
                self._transition(
                    session,
                    task,
                    TaskStatus.READY,
                    "Recovered interrupted task after restart; completed steps remain checkpointed.",
                )
                recovered.append(task.id)
        if recovered:
            logger.info("Recovered %d interrupted task(s).", len(recovered))
        return recovered
