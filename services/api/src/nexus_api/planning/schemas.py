from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class PlanStepSpec(BaseModel):
    step_index: int
    capability_id: str
    title: str
    params: dict[str, Any] = Field(default_factory=dict)
    depends_on: list[int] = Field(default_factory=list)


class ExecutionPlan(BaseModel):
    goal: str
    planner_mode: str = "deterministic"
    assumptions: list[str] = Field(default_factory=list)
    steps: list[PlanStepSpec] = Field(default_factory=list)
