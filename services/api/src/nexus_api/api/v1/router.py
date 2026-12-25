from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncGenerator
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from nexus_api.api.v1.schemas import (
    ApprovalDecisionRequest,
    AutonomousTaskRequest,
    CreateScheduleRequest,
    CreateTaskRequest,
    FilePreviewRequest,
    RunWorkflowRequest,
    SaveWorkflowRequest,
    StoreCredentialRequest,
    UpdateScheduleRequest,
    UpdateSettingsRequest,
    UpdateWorkflowRequest,
)
from nexus_api.capabilities.base import ExecutionContext
from nexus_api.core.enums import ApprovalStatus, TaskStatus
from nexus_api.core.logging import redact_value
from nexus_api.persistence.models import (
    AIUsageRecord,
    ApprovalRequest,
    Artifact,
    ExecutionEvent,
    ScheduledTask,
    Task,
    UserSetting,
    Workflow,
)
from nexus_api.security.paths import SecurityViolationError
from sqlalchemy import desc, select

router = APIRouter(prefix="/api/v1")


def _get_effective_settings(request: Request) -> dict[str, Any]:
    app_settings = request.app.state.settings
    db = request.app.state.db
    with db.session() as session:
        rows = session.scalars(select(UserSetting)).all()
        stored = {r.key: r.value_json for r in rows}

    env_roots = [str(p) for p in app_settings.approved_roots]
    stored_roots = stored.get("approved_roots", {}).get("roots")
    approved_roots = stored_roots if isinstance(stored_roots, list) else env_roots

    allow_cloud = stored.get("ai", {}).get("allow_cloud_ai", app_settings.allow_cloud_ai)
    ollama_model = stored.get("ai", {}).get("ollama_model", app_settings.ollama_model)
    ollama_base_url = stored.get("ai", {}).get("ollama_base_url", app_settings.ollama_base_url)

    return {
        "approved_roots": [str(Path(r).resolve()) for r in approved_roots if str(r).strip()],
        "allow_cloud_ai": bool(allow_cloud),
        "ollama_model": str(ollama_model),
        "ollama_base_url": str(ollama_base_url),
    }


def _approved_roots_paths(request: Request) -> list[Path]:
    return [Path(r) for r in _get_effective_settings(request)["approved_roots"]]


def _serialize_task(task: Task, include_details: bool = False) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": task.id,
        "instruction": task.instruction,
        "status": task.status,
        "root_path": task.root_path,
        "planner_mode": task.planner_mode,
        "workflow_id": task.workflow_id,
        "idempotency_key": task.idempotency_key,
        "error_message": task.error_message,
        "summary": task.summary_json or {},
        "created_at": task.created_at.isoformat() if task.created_at else None,
        "updated_at": task.updated_at.isoformat() if task.updated_at else None,
    }
    if include_details:
        data["plan"] = task.plan_json or {}
        data["steps"] = [
            {
                "id": s.id,
                "step_index": s.step_index,
                "capability_id": s.capability_id,
                "title": s.title,
                "risk_level": s.risk_level,
                "status": s.status,
                "params": s.params_json or {},
                "depends_on": s.depends_on_json or [],
                "output": s.output_json or {},
                "error_classification": s.error_classification,
                "error_message": s.error_message,
                "started_at": s.started_at.isoformat() if s.started_at else None,
                "finished_at": s.finished_at.isoformat() if s.finished_at else None,
            }
            for s in task.steps
        ]
        data["approvals"] = [
            {
                "id": a.id,
                "step_id": a.step_id,
                "capability_id": a.capability_id,
                "risk_level": a.risk_level,
                "params_hash": a.params_hash,
                "reason": a.reason,
                "status": a.status,
                "preview": a.preview_json or {},
                "decision_note": a.decision_note,
                "created_at": a.created_at.isoformat() if a.created_at else None,
                "decided_at": a.decided_at.isoformat() if a.decided_at else None,
            }
            for a in task.approvals
        ]
        data["verifications"] = [
            {
                "id": v.id,
                "step_id": v.step_id,
                "verifier": v.verifier,
                "passed": v.passed,
                "evidence": v.evidence_json or {},
                "checked_at": v.checked_at.isoformat() if v.checked_at else None,
            }
            for v in task.verifications
        ]
        data["checkpoints"] = [
            {
                "id": c.id,
                "step_id": c.step_id,
                "phase": c.phase,
                "state": c.state_json or {},
                "created_at": c.created_at.isoformat() if c.created_at else None,
            }
            for c in task.checkpoints
        ]
        data["artifacts"] = [
            {
                "id": art.id,
                "name": art.name,
                "kind": art.kind,
                "path": art.path,
                "created_at": art.created_at.isoformat() if art.created_at else None,
            }
            for art in task.artifacts
        ]
        data["events"] = [
            {
                "id": ev.id,
                "step_id": ev.step_id,
                "event_type": ev.event_type,
                "level": ev.level,
                "message": ev.message,
                "payload": ev.payload_json or {},
                "created_at": ev.created_at.isoformat() if ev.created_at else None,
            }
            for ev in task.events
        ]
    return data


@router.get("/health")
async def health(request: Request) -> dict[str, Any]:
    db = request.app.state.db
    ollama = request.app.state.ollama
    ollama_status = await ollama.check_health(timeout=1.5)
    with db.session() as session:
        total_tasks = len(session.scalars(select(Task.id)).all())
        pending_approvals = len(
            session.scalars(select(ApprovalRequest.id).where(ApprovalRequest.status == ApprovalStatus.PENDING.value)).all()
        )
        workflows_count = len(session.scalars(select(Workflow.id)).all())

    return {
        "status": "ok",
        "version": "0.1.0",
        "database": "sqlite_wal",
        "ollama": ollama_status,
        "stats": {
            "total_tasks": total_tasks,
            "pending_approvals": pending_approvals,
            "workflows": workflows_count,
        },
        "approved_roots_count": len(_approved_roots_paths(request)),
    }


@router.get("/capabilities")
def list_capabilities(request: Request) -> dict[str, Any]:
    specs = request.app.state.registry.list_specs()
    return {"capabilities": [s.model_dump() for s in specs]}


@router.get("/connectors")
def list_connectors(request: Request) -> dict[str, Any]:
    connectors = getattr(request.app.state, "connectors", [])
    return {"connectors": [c.status().model_dump() for c in connectors]}


@router.get("/ai/providers")
async def ai_providers(request: Request) -> dict[str, Any]:
    eff = _get_effective_settings(request)
    return await request.app.state.gateway.provider_status(
        allow_cloud_ai=eff["allow_cloud_ai"],
        ollama_model=eff["ollama_model"],
    )


@router.get("/ai/usage")
def ai_usage(request: Request) -> dict[str, Any]:
    with request.app.state.db.session() as session:
        rows = session.scalars(select(AIUsageRecord).order_by(desc(AIUsageRecord.created_at)).limit(50)).all()
        return {
            "records": [
                {
                    "id": r.id,
                    "provider": r.provider,
                    "model": r.model,
                    "purpose": r.purpose,
                    "succeeded": r.succeeded,
                    "local_only": r.local_only,
                    "prompt_tokens": r.prompt_tokens,
                    "completion_tokens": r.completion_tokens,
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
                for r in rows
            ]
        }


@router.get("/security/credentials")
def list_credential_refs(request: Request) -> dict[str, Any]:
    vault = request.app.state.vault
    return {"backend": vault.backend, "references": vault.list_references()}


@router.post("/security/credentials")
def store_credential(payload: StoreCredentialRequest, request: Request) -> dict[str, Any]:
    vault = request.app.state.vault
    vault.set_secret(payload.ref_name.strip(), payload.secret_value)
    return {"stored": True, "ref_name": payload.ref_name.strip(), "backend": vault.backend}


@router.delete("/security/credentials/{ref_name}")
def delete_credential(ref_name: str, request: Request) -> dict[str, Any]:
    deleted = request.app.state.vault.delete_secret(ref_name)
    if not deleted:
        raise HTTPException(status_code=404, detail="Credential reference not found")
    return {"deleted": True, "ref_name": ref_name}


@router.get("/audit/export")
def export_audit(request: Request) -> dict[str, Any]:
    with request.app.state.db.session() as session:
        tasks = session.scalars(select(Task).order_by(desc(Task.created_at)).limit(200)).all()
        approvals = session.scalars(select(ApprovalRequest).order_by(desc(ApprovalRequest.created_at)).limit(200)).all()
        return redact_value(
            {
                "exported_count": len(tasks),
                "tasks": [
                    {
                        "id": t.id,
                        "instruction": t.instruction,
                        "status": t.status,
                        "planner_mode": t.planner_mode,
                        "root_path": t.root_path,
                        "created_at": t.created_at.isoformat() if t.created_at else None,
                    }
                    for t in tasks
                ],
                "approvals": [
                    {
                        "id": a.id,
                        "task_id": a.task_id,
                        "capability_id": a.capability_id,
                        "risk_level": a.risk_level,
                        "params_hash": a.params_hash,
                        "status": a.status,
                        "decided_at": a.decided_at.isoformat() if a.decided_at else None,
                    }
                    for a in approvals
                ],
            }
        )


@router.get("/schedules")
def list_schedules(request: Request) -> dict[str, Any]:
    with request.app.state.db.session() as session:
        rows = session.scalars(select(ScheduledTask).order_by(desc(ScheduledTask.created_at))).all()
        return {
            "schedules": [
                {
                    "id": s.id,
                    "name": s.name,
                    "instruction": s.instruction,
                    "root_path": s.root_path,
                    "interval_minutes": s.interval_minutes,
                    "auto_approve_l2": s.auto_approve_l2,
                    "enabled": s.enabled,
                    "last_task_id": s.last_task_id,
                    "last_run_at": s.last_run_at.isoformat() if s.last_run_at else None,
                    "created_at": s.created_at.isoformat() if s.created_at else None,
                }
                for s in rows
            ]
        }


@router.post("/schedules")
def create_schedule(payload: CreateScheduleRequest, request: Request) -> dict[str, Any]:
    with request.app.state.db.session() as session:
        sched = ScheduledTask(
            name=payload.name.strip(),
            instruction=payload.instruction.strip(),
            root_path=payload.root_path.strip(),
            interval_minutes=payload.interval_minutes,
            auto_approve_l2=payload.auto_approve_l2,
            enabled=True,
        )
        session.add(sched)
        session.flush()
        request.app.state.scheduler.register_job(sched)
        return {
            "id": sched.id,
            "name": sched.name,
            "instruction": sched.instruction,
            "root_path": sched.root_path,
            "interval_minutes": sched.interval_minutes,
            "auto_approve_l2": sched.auto_approve_l2,
            "enabled": sched.enabled,
        }


@router.patch("/schedules/{schedule_id}")
def update_schedule(schedule_id: str, payload: UpdateScheduleRequest, request: Request) -> dict[str, Any]:
    with request.app.state.db.session() as session:
        sched = session.get(ScheduledTask, schedule_id)
        if sched is None:
            raise HTTPException(status_code=404, detail="Schedule not found")
        if payload.enabled is not None:
            sched.enabled = payload.enabled
        if payload.interval_minutes is not None:
            sched.interval_minutes = payload.interval_minutes
        request.app.state.scheduler.register_job(sched)
        return {"id": sched.id, "enabled": sched.enabled, "interval_minutes": sched.interval_minutes}


@router.delete("/schedules/{schedule_id}")
def delete_schedule(schedule_id: str, request: Request) -> dict[str, Any]:
    with request.app.state.db.session() as session:
        sched = session.get(ScheduledTask, schedule_id)
        if sched is None:
            raise HTTPException(status_code=404, detail="Schedule not found")
        session.delete(sched)
    request.app.state.scheduler.remove_job(schedule_id)
    return {"deleted": True, "id": schedule_id}


@router.get("/settings")
def get_settings_endpoint(request: Request) -> dict[str, Any]:
    return _get_effective_settings(request)


@router.patch("/settings")
def update_settings_endpoint(payload: UpdateSettingsRequest, request: Request) -> dict[str, Any]:
    db = request.app.state.db
    with db.session() as session:
        if payload.approved_roots is not None:
            normalized = []
            for raw in payload.approved_roots:
                p = Path(raw).expanduser().resolve()
                if not p.exists() or not p.is_dir():
                    raise HTTPException(status_code=400, detail=f"Directory does not exist: {p}")
                normalized.append(str(p))
            existing = session.get(UserSetting, "approved_roots")
            if existing:
                existing.value_json = {"roots": normalized}
            else:
                session.add(UserSetting(key="approved_roots", value_json={"roots": normalized}))

        if any(v is not None for v in (payload.allow_cloud_ai, payload.ollama_model, payload.ollama_base_url)):
            existing_ai = session.get(UserSetting, "ai")
            current = dict(existing_ai.value_json) if existing_ai else {}
            if payload.allow_cloud_ai is not None:
                current["allow_cloud_ai"] = payload.allow_cloud_ai
            if payload.ollama_model is not None:
                current["ollama_model"] = payload.ollama_model
            if payload.ollama_base_url is not None:
                current["ollama_base_url"] = payload.ollama_base_url
            if existing_ai:
                existing_ai.value_json = current
            else:
                session.add(UserSetting(key="ai", value_json=current))

    return _get_effective_settings(request)


@router.get("/tasks")
def list_tasks(request: Request, status: str | None = None, limit: int = 50) -> dict[str, Any]:
    db = request.app.state.db
    with db.session() as session:
        stmt = select(Task).order_by(desc(Task.created_at)).limit(min(limit, 200))
        if status:
            stmt = stmt.where(Task.status == status.upper())
        tasks = session.scalars(stmt).all()
        return {"tasks": [_serialize_task(t) for t in tasks]}


@router.post("/tasks")
def create_task(payload: CreateTaskRequest, request: Request) -> dict[str, Any]:
    coordinator = request.app.state.coordinator
    roots = _approved_roots_paths(request)
    task_id = coordinator.create_and_plan_task(
        instruction=payload.instruction,
        root_path=payload.root_path,
        approved_roots=roots,
        auto_approve_l2=payload.auto_approve_l2,
        use_llm=payload.use_llm,
        idempotency_key=payload.idempotency_key,
    )

    with request.app.state.db.session() as session:
        task = session.get(Task, task_id)
        if task and task.status == TaskStatus.READY.value:
            should_run = True
        else:
            should_run = False

    if should_run:
        coordinator.execute_task(task_id, approved_roots=roots)

    with request.app.state.db.session() as session:
        task = session.get(Task, task_id)
        if task is None:
            raise HTTPException(status_code=500, detail="Task disappeared after creation.")
        return _serialize_task(task, include_details=True)


@router.post("/tasks/autonomous")
def create_autonomous_task(payload: AutonomousTaskRequest, request: Request) -> dict[str, Any]:
    eff = _get_effective_settings(request)
    roots = [Path(r) for r in eff["approved_roots"]]
    task_id = request.app.state.agent_loop.run(
        goal=payload.goal,
        root_path=payload.root_path or (eff["approved_roots"][0] if eff["approved_roots"] else ""),
        approved_roots=roots,
        allow_cloud_ai=eff["allow_cloud_ai"],
        ollama_model=eff["ollama_model"],
        auto_approve_l2=payload.auto_approve_l2,
        max_steps=payload.max_steps,
    )
    with request.app.state.db.session() as session:
        task = session.get(Task, task_id)
        if task is None:
            raise HTTPException(status_code=500, detail="Autonomous task disappeared after execution.")
        return _serialize_task(task, include_details=True)


@router.get("/tasks/{task_id}")
def get_task(task_id: str, request: Request) -> dict[str, Any]:
    with request.app.state.db.session() as session:
        task = session.get(Task, task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="Task not found")
        return _serialize_task(task, include_details=True)


@router.post("/tasks/{task_id}/execute")
def execute_task(task_id: str, request: Request) -> dict[str, Any]:
    coordinator = request.app.state.coordinator
    roots = _approved_roots_paths(request)
    try:
        coordinator.execute_task(task_id, approved_roots=roots)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    with request.app.state.db.session() as session:
        task = session.get(Task, task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="Task not found")
        return _serialize_task(task, include_details=True)


@router.post("/tasks/{task_id}/cancel")
def cancel_task(task_id: str, request: Request) -> dict[str, Any]:
    coordinator = request.app.state.coordinator
    try:
        coordinator.cancel_task(task_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    with request.app.state.db.session() as session:
        task = session.get(Task, task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="Task not found")
        return _serialize_task(task, include_details=True)


@router.get("/tasks/{task_id}/events")
async def stream_task_events(task_id: str, request: Request) -> StreamingResponse:
    db = request.app.state.db

    async def event_gen() -> AsyncGenerator[str, None]:
        last_id = 0
        for _ in range(30):
            if await request.is_disconnected():
                break
            with db.session() as session:
                events = session.scalars(
                    select(ExecutionEvent)
                    .where(ExecutionEvent.task_id == task_id, ExecutionEvent.id > last_id)
                    .order_by(ExecutionEvent.id)
                ).all()
                task = session.get(Task, task_id)
                status = task.status if task else "UNKNOWN"
            for ev in events:
                last_id = ev.id
                payload = {
                    "id": ev.id,
                    "event_type": ev.event_type,
                    "level": ev.level,
                    "message": ev.message,
                    "payload": ev.payload_json or {},
                    "created_at": ev.created_at.isoformat() if ev.created_at else None,
                }
                yield f"data: {json.dumps(payload)}\n\n"
            if status in {
                TaskStatus.COMPLETED.value,
                TaskStatus.FAILED.value,
                TaskStatus.CANCELLED.value,
                TaskStatus.AWAITING_APPROVAL.value,
            }:
                yield f"event: status\ndata: {json.dumps({'status': status})}\n\n"
                break
            await asyncio.sleep(0.5)

    return StreamingResponse(event_gen(), media_type="text/event-stream")


@router.get("/approvals")
def list_approvals(request: Request, status: str | None = None) -> dict[str, Any]:
    with request.app.state.db.session() as session:
        stmt = select(ApprovalRequest).order_by(desc(ApprovalRequest.created_at))
        if status:
            stmt = stmt.where(ApprovalRequest.status == status.upper())
        reqs = session.scalars(stmt).all()
        items = []
        for req in reqs:
            task = session.get(Task, req.task_id)
            items.append(
                {
                    "id": req.id,
                    "task_id": req.task_id,
                    "task_instruction": task.instruction if task else "",
                    "step_id": req.step_id,
                    "capability_id": req.capability_id,
                    "risk_level": req.risk_level,
                    "params_hash": req.params_hash,
                    "reason": req.reason,
                    "status": req.status,
                    "preview": req.preview_json or {},
                    "decision_note": req.decision_note,
                    "created_at": req.created_at.isoformat() if req.created_at else None,
                    "decided_at": req.decided_at.isoformat() if req.decided_at else None,
                }
            )
        return {"approvals": items}


@router.post("/approvals/{approval_id}/decide")
def decide_approval(approval_id: str, payload: ApprovalDecisionRequest, request: Request) -> dict[str, Any]:
    coordinator = request.app.state.coordinator
    roots = _approved_roots_paths(request)
    try:
        decision = coordinator.decide_approval(approval_id, approved=payload.approved, note=payload.note)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    if payload.approved and payload.execute_immediately and decision["status"] == TaskStatus.READY.value:
        coordinator.execute_task(decision["task_id"], approved_roots=roots)

    with request.app.state.db.session() as session:
        task = session.get(Task, decision["task_id"])
        return {
            "approval_status": decision["approval_status"],
            "task": _serialize_task(task, include_details=True) if task else None,
        }


@router.post("/tasks/{task_id}/save-workflow")
def save_workflow(task_id: str, payload: SaveWorkflowRequest, request: Request) -> dict[str, Any]:
    with request.app.state.db.session() as session:
        task = session.get(Task, task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="Task not found")
        if task.status != TaskStatus.COMPLETED.value:
            raise HTTPException(status_code=400, detail="Only completed tasks can be saved as reusable workflows.")

        steps_template = [
            {
                "step_index": s.step_index,
                "capability_id": s.capability_id,
                "title": s.title,
                "params": {k: ("{{root_path}}" if k == "directory" else v) for k, v in (s.params_json or {}).items()},
            }
            for s in task.steps
        ]
        wf = Workflow(
            name=payload.name.strip(),
            description=payload.description.strip() or f"Saved from task: {task.instruction[:120]}",
            category=payload.category,
            enabled=True,
            version=1,
            instruction_template=task.instruction,
            parameters_json=[{"name": "root_path", "type": "directory", "required": True}],
            steps_json=steps_template,
        )
        session.add(wf)
        session.flush()
        return {
            "id": wf.id,
            "name": wf.name,
            "description": wf.description,
            "category": wf.category,
            "enabled": wf.enabled,
            "version": wf.version,
            "instruction_template": wf.instruction_template,
            "parameters": wf.parameters_json,
            "steps": wf.steps_json,
            "created_at": wf.created_at.isoformat() if wf.created_at else None,
        }


@router.get("/workflows")
def list_workflows(request: Request) -> dict[str, Any]:
    with request.app.state.db.session() as session:
        wfs = session.scalars(select(Workflow).order_by(desc(Workflow.created_at))).all()
        return {
            "workflows": [
                {
                    "id": w.id,
                    "name": w.name,
                    "description": w.description,
                    "category": w.category,
                    "enabled": w.enabled,
                    "version": w.version,
                    "instruction_template": w.instruction_template,
                    "parameters": w.parameters_json or [],
                    "steps": w.steps_json or [],
                    "created_at": w.created_at.isoformat() if w.created_at else None,
                }
                for w in wfs
            ]
        }


@router.patch("/workflows/{workflow_id}")
def update_workflow(workflow_id: str, payload: UpdateWorkflowRequest, request: Request) -> dict[str, Any]:
    with request.app.state.db.session() as session:
        wf = session.get(Workflow, workflow_id)
        if wf is None:
            raise HTTPException(status_code=404, detail="Workflow not found")
        changed = False
        if payload.name is not None:
            wf.name = payload.name.strip()
            changed = True
        if payload.description is not None:
            wf.description = payload.description.strip()
            changed = True
        if payload.enabled is not None:
            wf.enabled = payload.enabled
        if changed:
            wf.version += 1
        return {
            "id": wf.id,
            "name": wf.name,
            "description": wf.description,
            "enabled": wf.enabled,
            "version": wf.version,
        }


@router.post("/workflows/{workflow_id}/clone")
def clone_workflow(workflow_id: str, request: Request) -> dict[str, Any]:
    with request.app.state.db.session() as session:
        src = session.get(Workflow, workflow_id)
        if src is None:
            raise HTTPException(status_code=404, detail="Workflow not found")
        clone = Workflow(
            name=f"{src.name} (Copy)",
            description=src.description,
            category=src.category,
            enabled=src.enabled,
            version=1,
            instruction_template=src.instruction_template,
            parameters_json=list(src.parameters_json or []),
            steps_json=list(src.steps_json or []),
        )
        session.add(clone)
        session.flush()
        return {
            "id": clone.id,
            "name": clone.name,
            "description": clone.description,
            "category": clone.category,
            "enabled": clone.enabled,
            "version": clone.version,
        }


@router.get("/workflows/{workflow_id}/export")
def export_workflow(workflow_id: str, request: Request) -> dict[str, Any]:
    with request.app.state.db.session() as session:
        wf = session.get(Workflow, workflow_id)
        if wf is None:
            raise HTTPException(status_code=404, detail="Workflow not found")
        return {
            "schema_version": "1.0",
            "name": wf.name,
            "description": wf.description,
            "category": wf.category,
            "version": wf.version,
            "instruction_template": wf.instruction_template,
            "parameters": wf.parameters_json or [],
            "steps": wf.steps_json or [],
        }


@router.delete("/workflows/{workflow_id}")
def delete_workflow(workflow_id: str, request: Request) -> dict[str, Any]:
    with request.app.state.db.session() as session:
        wf = session.get(Workflow, workflow_id)
        if wf is None:
            raise HTTPException(status_code=404, detail="Workflow not found")
        session.delete(wf)
        return {"deleted": True, "id": workflow_id}


@router.post("/workflows/{workflow_id}/run")
def run_workflow(workflow_id: str, payload: RunWorkflowRequest, request: Request) -> dict[str, Any]:
    with request.app.state.db.session() as session:
        wf = session.get(Workflow, workflow_id)
        if wf is None:
            raise HTTPException(status_code=404, detail="Workflow not found")
        if not wf.enabled:
            raise HTTPException(status_code=400, detail="Workflow is disabled.")
        instruction = wf.instruction_template

    substitutions = {"root_path": payload.root_path}
    for key, value in payload.parameters.items():
        if key and isinstance(value, str) and len(key) <= 64 and len(value) <= 500:
            substitutions[key] = value
    for key, value in substitutions.items():
        instruction = instruction.replace("{{" + key + "}}", value)

    req_model = CreateTaskRequest(
        instruction=instruction,
        root_path=payload.root_path,
        auto_approve_l2=payload.auto_approve_l2,
    )
    return create_task(req_model, request)


@router.post("/files/preview")
def preview_files(payload: FilePreviewRequest, request: Request) -> dict[str, Any]:
    roots = _approved_roots_paths(request)
    cap = request.app.state.registry.get("files.discover")
    ctx = ExecutionContext(
        task_id="preview",
        step_id="preview",
        approved_roots=roots,
        artifacts_dir=request.app.state.settings.artifacts_dir,
    )
    try:
        result = cap.execute(
            {"directory": payload.directory, "extensions": payload.extensions, "recursive": payload.recursive},
            ctx,
        )
        return result.output
    except SecurityViolationError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/artifacts/{artifact_id}/download")
def download_artifact(artifact_id: str, request: Request) -> FileResponse:
    with request.app.state.db.session() as session:
        art = session.get(Artifact, artifact_id)
        if art is None:
            raise HTTPException(status_code=404, detail="Artifact not found")
        path = Path(art.path).resolve()
        artifacts_root = request.app.state.settings.artifacts_dir.resolve()
        try:
            path.relative_to(artifacts_root)
        except ValueError as exc:
            raise HTTPException(status_code=403, detail="Artifact path outside artifacts directory.") from exc
        if not path.exists() or not path.is_file():
            raise HTTPException(status_code=404, detail="Artifact file missing on disk.")
        return FileResponse(path=str(path), filename=art.name)
