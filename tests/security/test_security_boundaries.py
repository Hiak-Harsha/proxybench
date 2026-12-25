from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from nexus_api.core.config import Settings
from nexus_api.core.enums import TaskStatus
from nexus_api.main import create_app
from nexus_api.persistence.models import TaskStep
from nexus_api.security.paths import SecurityViolationError, resolve_confined_path


def test_path_traversal_and_outside_root_blocked(tmp_path: Path) -> None:
    approved = tmp_path / "allowed"
    approved.mkdir()
    outside = tmp_path / "secret"
    outside.mkdir()

    with pytest.raises(SecurityViolationError):
        resolve_confined_path(outside / "file.txt", [approved])

    with pytest.raises(SecurityViolationError):
        resolve_confined_path(str(approved / ".." / "secret" / "file.txt"), [approved])

    with pytest.raises(SecurityViolationError):
        resolve_confined_path(approved / "file.txt", [])


def test_api_denies_task_outside_approved_root(tmp_path: Path) -> None:
    approved = tmp_path / "allowed"
    approved.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()

    cfg = Settings(
        data_dir=tmp_path / "data",
        artifacts_dir=tmp_path / "artifacts",
        NEXUS_APPROVED_ROOTS=str(approved),
    )
    client = TestClient(create_app(cfg))

    resp = client.post(
        "/api/v1/tasks",
        json={"instruction": "Organize all PDFs", "root_path": str(outside)},
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == TaskStatus.FAILED.value
    assert "outside approved roots" in (resp.json()["error_message"] or "")


def test_tampered_params_invalidate_approval(tmp_path: Path) -> None:
    approved = tmp_path / "allowed"
    approved.mkdir()
    (approved / "math_notes.pdf").write_bytes(b"%PDF-1.4\nMath\n%%EOF")

    cfg = Settings(
        data_dir=tmp_path / "data",
        artifacts_dir=tmp_path / "artifacts",
        NEXUS_APPROVED_ROOTS=str(approved),
    )
    app = create_app(cfg)
    client = TestClient(app)

    task = client.post(
        "/api/v1/tasks",
        json={"instruction": "Organize PDFs by subject", "root_path": str(approved)},
    ).json()
    approval_id = task["approvals"][0]["id"]
    step_id = task["approvals"][0]["step_id"]

    # Tamper with step parameters after approval request was generated
    with app.state.db.session() as session:
        step = session.get(TaskStep, step_id)
        assert step is not None
        step.params_json = {**step.params_json, "extensions": [".exe"]}

    resp = client.post(
        f"/api/v1/approvals/{approval_id}/decide",
        json={"approved": True},
    )
    assert resp.status_code == 409
    assert "invalidated" in resp.json()["detail"].lower()
