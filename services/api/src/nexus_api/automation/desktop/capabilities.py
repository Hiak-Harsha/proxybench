from __future__ import annotations

import os
from typing import Any

from nexus_api.capabilities.base import (
    Capability,
    CapabilityResult,
    CapabilitySpec,
    ExecutionContext,
    VerificationCheck,
)
from nexus_api.core.enums import RiskLevel


class DesktopListWindowsCapability(Capability):
    spec = CapabilitySpec(
        id="desktop.list_windows",
        name="List Open Windows (UIA)",
        description="Enumerate visible desktop windows using Windows UI Automation without interacting with them.",
        risk_level=RiskLevel.L0,
        timeout_seconds=30,
        requires_root_path=False,
        category="desktop",
        input_schema={"type": "object", "properties": {}},
    )

    def preview(self, params: dict[str, Any], ctx: ExecutionContext) -> dict[str, Any]:
        return {"action": "list_visible_windows_read_only", "platform": os.name}

    def execute(self, params: dict[str, Any], ctx: ExecutionContext) -> CapabilityResult:
        if os.name != "nt":
            raise RuntimeError("Windows UI Automation is only available on Windows hosts.")

        from pywinauto import Desktop

        try:
            desktop = Desktop(backend="uia")
            windows = desktop.windows(visible_only=True)
        except Exception as exc:
            raise RuntimeError(f"Desktop UIA inaccessible (session may be locked or headless): {exc}") from exc

        items: list[dict[str, Any]] = []
        for win in windows[:50]:
            try:
                title = (win.window_text() or "").strip()
                if not title:
                    continue
                rect = win.rectangle()
                items.append(
                    {
                        "title": title,
                        "control_type": getattr(win.element_info, "control_type", ""),
                        "process_id": getattr(win.element_info, "process_id", None),
                        "bounds": {
                            "left": rect.left,
                            "top": rect.top,
                            "right": rect.right,
                            "bottom": rect.bottom,
                        },
                    }
                )
            except Exception:
                continue

        return CapabilityResult(
            output={"window_count": len(items), "windows": items},
            summary=f"Discovered {len(items)} visible desktop window(s) via Windows UIA.",
        )

    def verify(self, params: dict[str, Any], result: CapabilityResult, ctx: ExecutionContext) -> VerificationCheck:
        count = result.output.get("window_count")
        return VerificationCheck(
            verifier="desktop.uia_enumeration_valid",
            passed=isinstance(count, int) and count >= 0,
            evidence={"window_count": count},
        )


class DesktopInspectWindowCapability(Capability):
    spec = CapabilitySpec(
        id="desktop.inspect_window",
        name="Inspect Window Controls (UIA)",
        description="Inspect accessible child controls inside a named desktop window (read-only).",
        risk_level=RiskLevel.L0,
        timeout_seconds=30,
        requires_root_path=False,
        category="desktop",
        input_schema={
            "type": "object",
            "properties": {
                "title_contains": {"type": "string"},
            },
            "required": ["title_contains"],
        },
    )

    def preview(self, params: dict[str, Any], ctx: ExecutionContext) -> dict[str, Any]:
        return {"action": "inspect_window_controls_read_only", "title_contains": str(params.get("title_contains", ""))}

    def execute(self, params: dict[str, Any], ctx: ExecutionContext) -> CapabilityResult:
        if os.name != "nt":
            raise RuntimeError("Windows UI Automation is only available on Windows hosts.")

        from pywinauto import Desktop

        query = str(params.get("title_contains", "")).strip().lower()
        if not query:
            raise ValueError("title_contains is required.")

        desktop = Desktop(backend="uia")
        match = None
        for win in desktop.windows(visible_only=True):
            try:
                if query in (win.window_text() or "").lower():
                    match = win
                    break
            except Exception:
                continue

        if match is None:
            raise LookupError(f"No visible window matching '{query}'.")

        controls: list[dict[str, str]] = []
        try:
            for ctrl in match.descendants()[:60]:
                name = (ctrl.window_text() or "").strip()
                ctype = str(getattr(ctrl.element_info, "control_type", ""))
                if name or ctype:
                    controls.append({"name": name[:80], "control_type": ctype})
        except Exception:
            pass

        return CapabilityResult(
            output={
                "window_title": match.window_text(),
                "control_count": len(controls),
                "controls": controls,
            },
            summary=f"Inspected '{match.window_text()}' ({len(controls)} accessible control(s)).",
        )

    def verify(self, params: dict[str, Any], result: CapabilityResult, ctx: ExecutionContext) -> VerificationCheck:
        return VerificationCheck(
            verifier="desktop.window_controls_inspected",
            passed=bool(result.output.get("window_title")),
            evidence={
                "window_title": result.output.get("window_title"),
                "control_count": result.output.get("control_count", 0),
            },
        )
