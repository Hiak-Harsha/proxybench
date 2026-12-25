from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from nexus_api.core.enums import RiskLevel
from pydantic import BaseModel, Field


class CapabilitySpec(BaseModel):
    id: str
    name: str
    description: str
    version: str = "1.0.0"
    risk_level: RiskLevel
    timeout_seconds: int = 60
    idempotent: bool = True
    requires_root_path: bool = True
    category: str = "files"
    input_schema: dict[str, Any] = Field(default_factory=dict)


@dataclass
class ExecutionContext:
    task_id: str
    step_id: str
    approved_roots: list[Path]
    artifacts_dir: Path
    prior_outputs: dict[str, dict[str, Any]] = field(default_factory=dict)


@dataclass
class VerificationCheck:
    verifier: str
    passed: bool
    evidence: dict[str, Any]


@dataclass
class CapabilityResult:
    output: dict[str, Any]
    summary: str = ""
    artifacts: list[dict[str, str]] = field(default_factory=list)


class Capability(ABC):
    spec: CapabilitySpec

    @abstractmethod
    def preview(self, params: dict[str, Any], ctx: ExecutionContext) -> dict[str, Any]:
        """Return a side-effect-free preview of what this capability will do."""

    @abstractmethod
    def execute(self, params: dict[str, Any], ctx: ExecutionContext) -> CapabilityResult:
        """Perform the deterministic operation."""

    @abstractmethod
    def verify(
        self,
        params: dict[str, Any],
        result: CapabilityResult,
        ctx: ExecutionContext,
    ) -> VerificationCheck:
        """Verify actual side effects independently of tool return status."""


class CapabilityRegistry:
    def __init__(self) -> None:
        self._capabilities: dict[str, Capability] = {}

    def register(self, capability: Capability) -> None:
        self._capabilities[capability.spec.id] = capability

    def get(self, capability_id: str) -> Capability:
        if capability_id not in self._capabilities:
            raise KeyError(f"Unknown capability: {capability_id}")
        return self._capabilities[capability_id]

    def has(self, capability_id: str) -> bool:
        return capability_id in self._capabilities

    def list_specs(self) -> list[CapabilitySpec]:
        return [cap.spec for cap in self._capabilities.values()]
