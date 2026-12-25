from pathlib import Path

from nexus_api.automation.desktop.capabilities import (
    DesktopConfirmSaveDialogCapability,
    DesktopInspectWindowCapability,
    DesktopInvokeControlCapability,
    DesktopListWindowsCapability,
)
from nexus_api.capabilities.base import ExecutionContext
from nexus_api.core.enums import RiskLevel
from nexus_api.main import build_registry


def test_desktop_capabilities_registered_with_expected_risk() -> None:
    registry = build_registry()
    assert registry.has("desktop.list_windows")
    assert registry.has("desktop.inspect_window")
    assert registry.has("desktop.invoke_control")
    assert registry.has("desktop.confirm_save_dialog")

    assert registry.get("desktop.list_windows").spec.risk_level == RiskLevel.L0
    assert registry.get("desktop.inspect_window").spec.risk_level == RiskLevel.L0
    assert registry.get("desktop.invoke_control").spec.risk_level == RiskLevel.L2
    assert registry.get("desktop.confirm_save_dialog").spec.risk_level == RiskLevel.L2


def test_desktop_invoke_preview_is_non_intrusive(tmp_path: Path) -> None:
    cap = DesktopInvokeControlCapability()
    ctx = ExecutionContext(
        task_id="t1",
        step_id="s1",
        approved_roots=[tmp_path],
        artifacts_dir=tmp_path,
    )
    prev = cap.preview(
        {"title_contains": "Sample App", "control_name": "Download", "control_type": "Button"},
        ctx,
    )
    assert prev["non_intrusive"] is True
    assert prev["action"] == "uia_invoke_background"
    assert prev["control_name"] == "Download"

    save_prev = DesktopConfirmSaveDialogCapability().preview({}, ctx)
    assert save_prev["non_intrusive"] is True
    assert save_prev["action"] == "win32_bm_click_save_dialog"

    # Also verify read-only previews succeed without invoking OS windows
    assert DesktopListWindowsCapability().preview({}, ctx)["action"] == "list_visible_windows_read_only"
    assert (
        DesktopInspectWindowCapability().preview({"title_contains": "Sample"}, ctx)["action"]
        == "inspect_window_controls_read_only"
    )
