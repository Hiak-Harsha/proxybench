from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class CreateTaskRequest(BaseModel):
    instruction: str = Field(min_length=2, max_length=2000)
    root_path: str = Field(min_length=1, max_length=500)
    auto_approve_l2: bool = False
    use_llm: bool = False
    idempotency_key: str | None = Field(default=None, max_length=128)


class ApprovalDecisionRequest(BaseModel):
    approved: bool
    note: str | None = Field(default=None, max_length=500)
    execute_immediately: bool = True


class SaveWorkflowRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    description: str = ""
    category: str = "files"


class UpdateWorkflowRequest(BaseModel):
    name: str | None = None
    description: str | None = None
    enabled: bool | None = None


class RunWorkflowRequest(BaseModel):
    root_path: str = Field(min_length=1, max_length=500)
    auto_approve_l2: bool = False
    parameters: dict[str, str] = Field(default_factory=dict)


class UpdateSettingsRequest(BaseModel):
    approved_roots: list[str] | None = None
    allow_cloud_ai: bool | None = None
    ollama_model: str | None = None
    ollama_base_url: str | None = None


class FilePreviewRequest(BaseModel):
    directory: str = Field(min_length=1, max_length=500)
    extensions: list[str] = Field(default_factory=list)
    recursive: bool = False


class GenericMessageResponse(BaseModel):
    status: str
    data: dict[str, Any] = Field(default_factory=dict)


class StoreCredentialRequest(BaseModel):
    ref_name: str = Field(min_length=2, max_length=80)
    secret_value: str = Field(min_length=1, max_length=4000)


class CreateScheduleRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    instruction: str = Field(min_length=2, max_length=2000)
    root_path: str = Field(min_length=1, max_length=500)
    interval_minutes: int = Field(ge=1, le=10080, default=60)
    auto_approve_l2: bool = False


class UpdateScheduleRequest(BaseModel):
    enabled: bool | None = None
    interval_minutes: int | None = Field(default=None, ge=1, le=10080)


class AutonomousTaskRequest(BaseModel):
    goal: str = Field(min_length=3, max_length=2000)
    root_path: str = Field(default="", max_length=500)
    auto_approve_l2: bool = False
    max_steps: int = Field(default=8, ge=1, le=12)
