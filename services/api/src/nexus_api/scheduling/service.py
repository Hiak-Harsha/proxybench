from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from apscheduler.schedulers.background import BackgroundScheduler
from nexus_api.core.enums import TaskStatus
from nexus_api.core.logging import get_logger
from nexus_api.execution.coordinator import ExecutionCoordinator
from nexus_api.persistence.db import Database
from nexus_api.persistence.models import ScheduledTask, Task, UserSetting
from sqlalchemy import select

logger = get_logger("scheduler")


class SchedulerService:
    """Durable APScheduler wrapper that runs saved recurring tasks on schedule."""

    def __init__(self, db: Database, coordinator: ExecutionCoordinator, default_roots: list[Path]) -> None:
        self.db = db
        self.coordinator = coordinator
        self.default_roots = default_roots
        self._scheduler = BackgroundScheduler(timezone="UTC")
        self._started = False

    def start(self) -> None:
        if self._started:
            return
        self._scheduler.start()
        self._started = True
        self.sync_from_db()
        logger.info("Scheduler started.")

    def shutdown(self) -> None:
        if self._started:
            self._scheduler.shutdown(wait=False)
            self._started = False
            logger.info("Scheduler stopped.")

    def _effective_roots(self) -> list[Path]:
        with self.db.session() as session:
            row = session.get(UserSetting, "approved_roots")
            if row and isinstance(row.value_json.get("roots"), list):
                return [Path(r).resolve() for r in row.value_json["roots"] if str(r).strip()]
        return self.default_roots

    def _execute_scheduled(self, schedule_id: str) -> None:
        with self.db.session() as session:
            sched = session.get(ScheduledTask, schedule_id)
            if sched is None or not sched.enabled:
                return
            instruction = sched.instruction
            root_path = sched.root_path
            auto_l2 = sched.auto_approve_l2

        roots = self._effective_roots()
        task_id = self.coordinator.create_and_plan_task(
            instruction=instruction,
            root_path=root_path,
            approved_roots=roots,
            auto_approve_l2=auto_l2,
        )
        with self.db.session() as session:
            task = session.get(Task, task_id)
            ready = bool(task and task.status == TaskStatus.READY.value)
        if ready:
            self.coordinator.execute_task(task_id, approved_roots=roots)

        with self.db.session() as session:
            sched = session.get(ScheduledTask, schedule_id)
            if sched:
                sched.last_run_at = datetime.now(UTC)
                sched.last_task_id = task_id

    def register_job(self, sched: ScheduledTask) -> None:
        if not self._started:
            return
        job_id = f"nexus_sched_{sched.id}"
        if self._scheduler.get_job(job_id):
            self._scheduler.remove_job(job_id)
        if not sched.enabled:
            return
        self._scheduler.add_job(
            self._execute_scheduled,
            trigger="interval",
            minutes=max(1, int(sched.interval_minutes)),
            id=job_id,
            args=[sched.id],
            replace_existing=True,
        )

    def remove_job(self, schedule_id: str) -> None:
        if not self._started:
            return
        job_id = f"nexus_sched_{schedule_id}"
        if self._scheduler.get_job(job_id):
            self._scheduler.remove_job(job_id)

    def sync_from_db(self) -> None:
        with self.db.session() as session:
            items = session.scalars(select(ScheduledTask).where(ScheduledTask.enabled.is_(True))).all()
            for sched in items:
                self.register_job(sched)
