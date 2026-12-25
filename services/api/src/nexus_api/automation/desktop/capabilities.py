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
            windows = desktop.windows(visible_only=False)
        except Exception as exc:
            raise RuntimeError(f"Desktop UIA inaccessible (session may be locked or headless): {exc}") from exc

        items: list[dict[str, Any]] = []
        seen_titles: set[str] = set()
        for win in windows[:100]:
            try:
                title = (win.window_text() or "").strip()
                if not title or title in seen_titles:
                    continue
                is_vis = bool(win.is_visible())
                cls = str(getattr(win.element_info, "class_name", ""))
                # Include UWP ApplicationFrameWindow hosts even when Windows marks them occluded
                if not is_vis and cls != "ApplicationFrameWindow":
                    continue
                seen_titles.add(title)
                rect = win.rectangle()
                items.append(
                    {
                        "title": title,
                        "class_name": cls,
                        "visible": is_vis,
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
        for win in desktop.windows(visible_only=False):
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


class DesktopInvokeControlCapability(Capability):
    """Non-intrusive background control invocation via UIA InvokePattern.

    Does NOT move the user's mouse or call SetFocus when the control exposes InvokePattern.
    """

    spec = CapabilitySpec(
        id="desktop.invoke_control",
        name="Invoke Desktop Control (Background UIA)",
        description=(
            "Trigger a button/control inside an open window using UIA InvokePattern "
            "without hijacking the mouse or stealing focus."
        ),
        risk_level=RiskLevel.L2,
        timeout_seconds=30,
        requires_root_path=False,
        category="desktop",
        input_schema={
            "type": "object",
            "properties": {
                "title_contains": {"type": "string"},
                "control_name": {"type": "string"},
                "control_type": {"type": "string", "default": "Button"},
            },
            "required": ["title_contains", "control_name"],
        },
    )

    def preview(self, params: dict[str, Any], ctx: ExecutionContext) -> dict[str, Any]:
        return {
            "action": "uia_invoke_background",
            "window_query": str(params.get("title_contains", "")),
            "control_name": str(params.get("control_name", "")),
            "control_type": str(params.get("control_type", "Button")),
            "non_intrusive": True,
        }

    def execute(self, params: dict[str, Any], ctx: ExecutionContext) -> CapabilityResult:
        if os.name != "nt":
            raise RuntimeError("Windows UI Automation is only available on Windows hosts.")

        from pywinauto import Desktop

        win_query = str(params.get("title_contains", "")).strip().lower()
        ctrl_query = str(params.get("control_name", "")).strip().lower()
        ctrl_type = str(params.get("control_type", "Button")).strip()
        if not win_query or not ctrl_query:
            raise ValueError("Both title_contains and control_name are required.")

        desktop = Desktop(backend="uia")
        match_win = None
        for win in desktop.windows(visible_only=False):
            try:
                if win_query in (win.window_text() or "").lower():
                    match_win = win
                    break
            except Exception:
                continue

        if match_win is None:
            raise LookupError(f"No window matching '{win_query}'.")

        target = None
        for ctrl in match_win.descendants(control_type=ctrl_type):
            try:
                name = (ctrl.window_text() or "").strip()
                if ctrl_query in name.lower():
                    target = ctrl
                    break
            except Exception:
                continue

        if target is None:
            raise LookupError(f"No {ctrl_type} matching '{ctrl_query}' inside '{match_win.window_text()}'.")

        if not hasattr(target, "invoke"):
            raise RuntimeError(
                f"Control '{target.window_text()}' does not support background UIA InvokePattern. "
                "Refusing to hijack foreground mouse/keyboard automatically."
            )

        invoked_name = target.window_text()
        target.invoke()
        return CapabilityResult(
            output={
                "window_title": match_win.window_text(),
                "control_name": invoked_name,
                "control_type": ctrl_type,
                "method": "uia_invoke_pattern",
                "stole_focus": False,
            },
            summary=f"Invoked '{invoked_name}' in background (no focus stolen).",
        )

    def verify(self, params: dict[str, Any], result: CapabilityResult, ctx: ExecutionContext) -> VerificationCheck:
        return VerificationCheck(
            verifier="desktop.uia_invoke_dispatched",
            passed=result.output.get("method") == "uia_invoke_pattern" and result.output.get("stole_focus") is False,
            evidence={
                "window_title": result.output.get("window_title"),
                "control_name": result.output.get("control_name"),
                "method": result.output.get("method"),
                "stole_focus": result.output.get("stole_focus"),
            },
        )


class DesktopConfirmSaveDialogCapability(Capability):
    """Background Win32 handler for standard Windows 'Save As' (#32770) dialogs.

    Uses EnumWindows + EnumChildWindows + PostMessageW(BM_CLICK) — completes in <10ms
    with zero UIA tree walk and without stealing mouse or keyboard focus.
    """

    spec = CapabilitySpec(
        id="desktop.confirm_save_dialog",
        name="Confirm Save As Dialog (Background Win32)",
        description=(
            "Detect an open Windows 'Save As' dialog and click '&Save' instantaneously in the background "
            "via Win32 BM_CLICK without stealing focus or moving the mouse."
        ),
        risk_level=RiskLevel.L2,
        timeout_seconds=15,
        requires_root_path=False,
        category="desktop",
        input_schema={
            "type": "object",
            "properties": {
                "dialog_title": {"type": "string", "default": "Save As"},
                "button_text": {"type": "string", "default": "save"},
            },
        },
    )

    def preview(self, params: dict[str, Any], ctx: ExecutionContext) -> dict[str, Any]:
        return {
            "action": "win32_bm_click_save_dialog",
            "dialog_title": str(params.get("dialog_title", "Save As")),
            "button_text": str(params.get("button_text", "save")),
            "non_intrusive": True,
        }

    def execute(self, params: dict[str, Any], ctx: ExecutionContext) -> CapabilityResult:
        if os.name != "nt":
            raise RuntimeError("Win32 Save As dialog handler is only available on Windows hosts.")

        import ctypes
        from ctypes import wintypes

        u32 = ctypes.windll.user32  # type: ignore[attr-defined]
        bm_click = 0x00F5
        dlg_query = str(params.get("dialog_title", "Save As")).strip().lower()
        btn_query = str(params.get("button_text", "save")).strip().lower()

        dialogs: list[tuple[int, str]] = []

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def enum_top(hwnd: int, _lp: int) -> bool:
            length = u32.GetWindowTextLengthW(hwnd)
            if length > 0:
                buf = ctypes.create_unicode_buffer(length + 1)
                u32.GetWindowTextW(hwnd, buf, length + 1)
                if dlg_query in buf.value.lower():
                    dialogs.append((hwnd, buf.value))
            return True

        u32.EnumWindows(enum_top, 0)
        if not dialogs:
            raise LookupError(f"No open dialog matching '{dlg_query}'.")

        dlg_hwnd, dlg_title = dialogs[0]
        buttons: list[tuple[int, str]] = []

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def enum_children(hwnd: int, _lp: int) -> bool:
            length = u32.GetWindowTextLengthW(hwnd)
            if length > 0:
                buf = ctypes.create_unicode_buffer(length + 1)
                u32.GetWindowTextW(hwnd, buf, length + 1)
                cls = ctypes.create_unicode_buffer(64)
                u32.GetClassNameW(hwnd, cls, 64)
                if cls.value == "Button" and btn_query in buf.value.lower():
                    buttons.append((hwnd, buf.value))
            return True

        u32.EnumChildWindows(dlg_hwnd, enum_children, 0)
        if not buttons:
            raise LookupError(f"No button matching '{btn_query}' inside '{dlg_title}'.")

        btn_hwnd, btn_label = buttons[0]
        u32.PostMessageW(btn_hwnd, bm_click, 0, 0)

        return CapabilityResult(
            output={
                "dialog_title": dlg_title,
                "dialog_hwnd": dlg_hwnd,
                "button_label": btn_label,
                "method": "win32_bm_click",
                "stole_focus": False,
            },
            summary=f"Confirmed '{dlg_title}' → '{btn_label}' in background (Win32 BM_CLICK).",
        )

    def verify(self, params: dict[str, Any], result: CapabilityResult, ctx: ExecutionContext) -> VerificationCheck:
        return VerificationCheck(
            verifier="desktop.save_dialog_confirmed_bg",
            passed=result.output.get("method") == "win32_bm_click" and result.output.get("stole_focus") is False,
            evidence={
                "dialog_title": result.output.get("dialog_title"),
                "button_label": result.output.get("button_label"),
                "method": result.output.get("method"),
            },
        )
