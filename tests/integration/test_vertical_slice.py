from pathlib import Path

from fastapi.testclient import TestClient
from nexus_api.core.config import Settings
from nexus_api.core.enums import TaskStatus
from nexus_api.main import create_app
from nexus_api.persistence.models import Task


def _make_client(tmp_path: Path) -> tuple[TestClient, Path]:
    docs_dir = tmp_path / "docs"
    docs_dir.mkdir()
    data_dir = tmp_path / "data"
    artifacts_dir = tmp_path / "artifacts"

    cfg = Settings(
        data_dir=data_dir,
        artifacts_dir=artifacts_dir,
        NEXUS_APPROVED_ROOTS=str(docs_dir),
    )
    app = create_app(cfg)
    return TestClient(app), docs_dir


def test_organize_pdfs_approval_verify_and_workflow_reuse(tmp_path: Path) -> None:
    client, docs_dir = _make_client(tmp_path)
    (docs_dir / "calculus_week1.pdf").write_bytes(b"%PDF-1.4\nDerivatives and integrals\n%%EOF")
    (docs_dir / "neural_networks_intro.pdf").write_bytes(b"%PDF-1.4\nDeep learning basics\n%%EOF")
    (docs_dir / "tax_receipt_2026.pdf").write_bytes(b"%PDF-1.4\nReceipt total\n%%EOF")

    resp = client.post(
        "/api/v1/tasks",
        json={"instruction": "Organize all PDFs by subject", "root_path": str(docs_dir)},
    )
    assert resp.status_code == 200
    task = resp.json()
    assert task["status"] == TaskStatus.AWAITING_APPROVAL.value
    assert len(task["approvals"]) == 1
    approval_id = task["approvals"][0]["id"]

    # Files must NOT have moved yet before approval
    assert (docs_dir / "calculus_week1.pdf").exists()

    # Approve and execute
    decide = client.post(
        f"/api/v1/approvals/{approval_id}/decide",
        json={"approved": True, "note": "Looks good", "execute_immediately": True},
    )
    assert decide.status_code == 200
    completed = decide.json()["task"]
    assert completed["status"] == TaskStatus.COMPLETED.value
    assert all(v["passed"] for v in completed["verifications"])
    assert len(completed["artifacts"]) >= 1

    # Verify real filesystem outcome
    assert (docs_dir / "Mathematics" / "calculus_week1.pdf").exists()
    assert (docs_dir / "Machine Learning" / "neural_networks_intro.pdf").exists()
    assert (docs_dir / "Finance" / "tax_receipt_2026.pdf").exists()

    # Save as reusable workflow
    wf_resp = client.post(
        f"/api/v1/tasks/{completed['id']}/save-workflow",
        json={"name": "Sort Study PDFs", "category": "files"},
    )
    assert wf_resp.status_code == 200
    wf_id = wf_resp.json()["id"]
    assert wf_id

    wfs = client.get("/api/v1/workflows").json()["workflows"]
    assert any(w["id"] == wf_id for w in wfs)


def test_duplicate_detection_and_idempotency(tmp_path: Path) -> None:
    client, docs_dir = _make_client(tmp_path)
    content = b"identical-content-bytes-12345"
    (docs_dir / "a.txt").write_bytes(content)
    (docs_dir / "b.txt").write_bytes(content)
    (docs_dir / "unique.txt").write_bytes(b"something-else")

    resp1 = client.post(
        "/api/v1/tasks",
        json={
            "instruction": "Find duplicate files",
            "root_path": str(docs_dir),
            "idempotency_key": "dup-check-001",
        },
    )
    assert resp1.status_code == 200
    t1 = resp1.json()
    assert t1["status"] == TaskStatus.COMPLETED.value
    dup_output = t1["steps"][1]["output"]
    assert dup_output["duplicate_group_count"] == 1
    assert dup_output["reclaimable_bytes"] == len(content)

    # Submitting same idempotency_key returns same task
    resp2 = client.post(
        "/api/v1/tasks",
        json={
            "instruction": "Find duplicate files",
            "root_path": str(docs_dir),
            "idempotency_key": "dup-check-001",
        },
    )
    assert resp2.status_code == 200
    assert resp2.json()["id"] == t1["id"]


def test_rejection_cancels_without_moving_files(tmp_path: Path) -> None:
    client, docs_dir = _make_client(tmp_path)
    (docs_dir / "quantum_notes.pdf").write_bytes(b"%PDF-1.4\nPhysics\n%%EOF")

    task = client.post(
        "/api/v1/tasks",
        json={"instruction": "Organize PDFs by subject", "root_path": str(docs_dir)},
    ).json()
    approval_id = task["approvals"][0]["id"]

    res = client.post(
        f"/api/v1/approvals/{approval_id}/decide",
        json={"approved": False, "note": "Do not move yet"},
    ).json()
    assert res["task"]["status"] == TaskStatus.CANCELLED.value
    assert (docs_dir / "quantum_notes.pdf").exists()


def test_restart_recovery_resumes_without_duplication(tmp_path: Path) -> None:
    docs_dir = tmp_path / "docs"
    docs_dir.mkdir()
    (docs_dir / "alpha.txt").write_text("hello", encoding="utf-8")
    (docs_dir / "beta.txt").write_text("hello", encoding="utf-8")

    cfg = Settings(
        data_dir=tmp_path / "data",
        artifacts_dir=tmp_path / "artifacts",
        NEXUS_APPROVED_ROOTS=str(docs_dir),
    )
    app = create_app(cfg)
    client = TestClient(app)

    task_id = app.state.coordinator.create_and_plan_task(
        instruction="Find duplicate files",
        root_path=str(docs_dir),
        approved_roots=[docs_dir.resolve()],
    )
    # Simulate process crash mid-flight
    with app.state.db.session() as session:
        task = session.get(Task, task_id)
        assert task is not None
        task.status = TaskStatus.RUNNING.value

    recovered = app.state.coordinator.recover_interrupted_tasks()
    assert task_id in recovered

    res = client.post(f"/api/v1/tasks/{task_id}/execute")
    assert res.status_code == 200
    assert res.json()["status"] == TaskStatus.COMPLETED.value
