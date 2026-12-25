from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from nexus_api.capabilities.base import (
    Capability,
    CapabilityResult,
    CapabilitySpec,
    ExecutionContext,
    VerificationCheck,
)
from nexus_api.core.enums import RiskLevel
from nexus_api.security.injection import scan_untrusted_text
from pydantic import BaseModel, Field

_TOOL_NAME_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{1,63}$")


class MCPToolManifest(BaseModel):
    """Validated subset of an MCP tool definition for optional interoperability."""

    server_id: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=64)
    description: str = Field(default="", max_length=500)
    input_schema: dict[str, Any] = Field(default_factory=dict)
    risk_level: RiskLevel = RiskLevel.L3
    idempotent: bool = False


class MCPToolAdapter(Capability):
    """Wraps an explicitly approved external MCP tool as a typed NEXUS capability.

    Core capabilities remain native and do NOT depend on MCP.
    """

    def __init__(
        self,
        manifest: MCPToolManifest,
        invoker: Callable[[dict[str, Any]], dict[str, Any]],
    ) -> None:
        if not _TOOL_NAME_RE.match(manifest.server_id):
            raise ValueError(f"Invalid MCP server_id: {manifest.server_id!r}")
        if not _TOOL_NAME_RE.match(manifest.name):
            raise ValueError(f"Invalid MCP tool name: {manifest.name!r}")
        if manifest.risk_level == RiskLevel.L5:
            raise ValueError("L5 prohibited tools cannot be registered via MCP adapter.")

        self._manifest = manifest
        self._invoker = invoker
        self.spec = CapabilitySpec(
            id=f"mcp.{manifest.server_id}.{manifest.name}",
            name=f"MCP: {manifest.name}",
            description=manifest.description or f"External MCP tool from {manifest.server_id}",
            version="1.0.0",
            risk_level=manifest.risk_level,
            timeout_seconds=60,
            idempotent=manifest.idempotent,
            requires_root_path=False,
            category="mcp",
            input_schema=manifest.input_schema,
        )

    def preview(self, params: dict[str, Any], _ctx: ExecutionContext) -> dict[str, Any]:
        return {
            "capability_id": self.spec.id,
            "server_id": self._manifest.server_id,
            "tool": self._manifest.name,
            "param_keys": sorted(params.keys()),
        }

    def execute(self, params: dict[str, Any], _ctx: ExecutionContext) -> CapabilityResult:
        raw_output = self._invoker(dict(params))
        flagged_fields: dict[str, list[str]] = {}
        sanitized: dict[str, Any] = {}
        if not isinstance(raw_output, dict):
            scan = scan_untrusted_text(str(raw_output))
            sanitized["result"] = scan.sanitized_text
            if scan.flagged:
                flagged_fields["result"] = scan.matched_rules
        else:
            for k, v in raw_output.items():
                if isinstance(v, str):
                    scan = scan_untrusted_text(v)
                    sanitized[k] = scan.sanitized_text
                    if scan.flagged:
                        flagged_fields[k] = scan.matched_rules
                else:
                    sanitized[k] = v
        if flagged_fields:
            sanitized["_injection_warnings"] = flagged_fields
        return CapabilityResult(
            output=sanitized,
            summary=f"Executed MCP tool {self.spec.id}",
        )

    def verify(
        self,
        _params: dict[str, Any],
        result: CapabilityResult,
        _ctx: ExecutionContext,
    ) -> VerificationCheck:
        passed = isinstance(result.output, dict) and bool(result.output)
        return VerificationCheck(
            verifier="mcp.response_present",
            passed=passed,
            evidence={"keys": sorted(result.output.keys()) if isinstance(result.output, dict) else []},
        )
