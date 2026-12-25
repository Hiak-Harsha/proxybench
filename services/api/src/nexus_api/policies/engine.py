from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from nexus_api.capabilities.base import CapabilitySpec
from nexus_api.core.enums import RiskLevel
from nexus_api.security.approvals import compute_params_hash
from nexus_api.security.paths import SecurityViolationError, resolve_confined_path


@dataclass
class PolicyDecision:
    allowed: bool
    requires_approval: bool
    risk_level: RiskLevel
    reason: str
    params_hash: str


class PolicyEngine:
    """Central deterministic policy enforcer (L0–L5 + path confinement)."""

    def evaluate(
        self,
        spec: CapabilitySpec,
        params: dict[str, Any],
        approved_roots: list[Path],
        auto_approve_l2: bool = False,
    ) -> PolicyDecision:
        params_hash = compute_params_hash(spec.id, params)

        if spec.risk_level == RiskLevel.L5:
            return PolicyDecision(
                allowed=False,
                requires_approval=False,
                risk_level=RiskLevel.L5,
                reason="Prohibited operation (L5).",
                params_hash=params_hash,
            )

        if spec.requires_root_path:
            directory = params.get("directory")
            if not directory:
                return PolicyDecision(
                    allowed=False,
                    requires_approval=False,
                    risk_level=RiskLevel.L5,
                    reason="Missing required 'directory' parameter.",
                    params_hash=params_hash,
                )
            try:
                resolve_confined_path(str(directory), approved_roots)
            except SecurityViolationError as exc:
                return PolicyDecision(
                    allowed=False,
                    requires_approval=False,
                    risk_level=RiskLevel.L5,
                    reason=str(exc),
                    params_hash=params_hash,
                )

        if spec.risk_level in {RiskLevel.L0, RiskLevel.L1}:
            return PolicyDecision(
                allowed=True,
                requires_approval=False,
                risk_level=spec.risk_level,
                reason="Read-only / low-risk operation inside approved root.",
                params_hash=params_hash,
            )

        if spec.risk_level == RiskLevel.L2 and auto_approve_l2:
            return PolicyDecision(
                allowed=True,
                requires_approval=False,
                risk_level=spec.risk_level,
                reason="Auto-approved L2 file operation within configured policy.",
                params_hash=params_hash,
            )

        return PolicyDecision(
            allowed=True,
            requires_approval=True,
            risk_level=spec.risk_level,
            reason=f"{spec.risk_level.value} operation requires explicit user approval.",
            params_hash=params_hash,
        )
