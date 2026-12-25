from pathlib import Path

from nexus_api.automation.files.classifier import classify_document
from nexus_api.capabilities.base import CapabilitySpec
from nexus_api.core.enums import RiskLevel, TaskStatus, can_transition
from nexus_api.core.logging import redact_value
from nexus_api.main import build_registry
from nexus_api.planning.planner import TaskPlanner
from nexus_api.policies.engine import PolicyEngine
from nexus_api.security.approvals import compute_params_hash


def test_state_machine_transitions() -> None:
    assert can_transition(TaskStatus.RECEIVED, TaskStatus.UNDERSTANDING)
    assert can_transition(TaskStatus.POLICY_CHECK, TaskStatus.AWAITING_APPROVAL)
    assert can_transition(TaskStatus.AWAITING_APPROVAL, TaskStatus.READY)
    assert not can_transition(TaskStatus.COMPLETED, TaskStatus.RUNNING)
    assert not can_transition(TaskStatus.CANCELLED, TaskStatus.READY)


def test_classifier_identifies_subjects(tmp_path: Path) -> None:
    math_pdf = tmp_path / "linear_algebra_lecture1.pdf"
    math_pdf.write_bytes(b"%PDF-1.4\nEigenvalues and Matrix Multiplication\n%%EOF")
    subject, confidence, reason = classify_document(math_pdf)
    assert subject == "Mathematics"
    assert confidence >= 0.7
    assert "name:" in reason

    invoice = tmp_path / "cloud_invoice_2026.pdf"
    invoice.write_bytes(b"%PDF-1.4\nMonthly invoice statement\n%%EOF")
    subject2, _, _ = classify_document(invoice)
    assert subject2 == "Finance"


def test_planner_routes_file_intents() -> None:
    registry = build_registry()
    planner = TaskPlanner(registry=registry)

    org_plan = planner.plan("Organize all PDFs by subject", r"C:\tmp\docs")
    assert [s.capability_id for s in org_plan.steps] == [
        "files.discover",
        "files.classify_plan",
        "files.organize_move",
    ]

    dup_plan = planner.plan("Find duplicate files in Downloads", r"C:\tmp\docs")
    assert [s.capability_id for s in dup_plan.steps] == [
        "files.discover",
        "files.find_duplicates",
    ]

    rename_plan = planner.plan("Rename all files with prefix lecture", r"C:\tmp\docs")
    assert rename_plan.steps[-1].capability_id == "files.bulk_rename"
    assert rename_plan.steps[-1].params["prefix"] == "lecture"


def test_policy_engine_risk_and_hashing(tmp_path: Path) -> None:
    policy = PolicyEngine()
    l0 = CapabilitySpec(id="files.discover", name="Discover", description="", risk_level=RiskLevel.L0)
    l2 = CapabilitySpec(id="files.organize_move", name="Move", description="", risk_level=RiskLevel.L2)
    l5 = CapabilitySpec(id="sys.bypass", name="Bypass", description="", risk_level=RiskLevel.L5)

    d0 = policy.evaluate(l0, {"directory": str(tmp_path)}, [tmp_path])
    assert d0.allowed and not d0.requires_approval

    d2 = policy.evaluate(l2, {"directory": str(tmp_path)}, [tmp_path], auto_approve_l2=False)
    assert d2.allowed and d2.requires_approval

    d2_auto = policy.evaluate(l2, {"directory": str(tmp_path)}, [tmp_path], auto_approve_l2=True)
    assert d2_auto.allowed and not d2_auto.requires_approval

    d5 = policy.evaluate(l5, {"directory": str(tmp_path)}, [tmp_path])
    assert not d5.allowed

    h1 = compute_params_hash("files.organize_move", {"a": 1, "b": 2})
    h2 = compute_params_hash("files.organize_move", {"b": 2, "a": 1})
    h3 = compute_params_hash("files.organize_move", {"b": 9, "a": 1})
    assert h1 == h2
    assert h1 != h3


def test_secret_redaction() -> None:
    sample = {"api_key": "sk-123", "nested": {"auth_token": "xyz", "safe": "ok"}}
    redacted = redact_value(sample)
    assert redacted["api_key"] == "[REDACTED]"
    assert redacted["nested"]["auth_token"] == "[REDACTED]"
    assert redacted["nested"]["safe"] == "ok"
