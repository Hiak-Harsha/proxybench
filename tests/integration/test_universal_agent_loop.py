import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from nexus_api.automation.universal.capabilities import (
    HttpRequestCapability,
    ReadTextFileCapability,
    RunCommandCapability,
    WriteTextFileCapability,
)
from nexus_api.capabilities.base import ExecutionContext
from nexus_api.core.config import Settings
from nexus_api.core.enums import TaskStatus
from nexus_api.main import build_registry, create_app
from nexus_api.orchestration.agent_loop import AutonomousAgentLoop
from nexus_api.persistence.models import Task
from nexus_api.policies.engine import PolicyEngine
from nexus_api.security.paths import SecurityViolationError


def test_universal_file_read_write_and_command_execution(tmp_path: Path) -> None:
    ctx = ExecutionContext(
        task_id="u1",
        step_id="s1",
        approved_roots=[tmp_path],
        artifacts_dir=tmp_path / "artifacts",
    )
    writer = WriteTextFileCapability()
    reader = ReadTextFileCapability()
    runner = RunCommandCapability()

    target = tmp_path / "hello.txt"
    w_res = writer.execute({"path": str(target), "directory": str(tmp_path), "content": "ProxyBench OK"}, ctx)
    assert writer.verify({"path": str(target), "content": "ProxyBench OK"}, w_res, ctx).passed is True

    r_res = reader.execute({"path": str(target), "directory": str(tmp_path)}, ctx)
    assert r_res.output["content"] == "ProxyBench OK"
    assert reader.verify({"path": str(target)}, r_res, ctx).passed is True

    cmd_res = runner.execute(
        {"directory": str(tmp_path), "argv": ["python", "-c", "print('universal-ok')"]},
        ctx,
    )
    assert cmd_res.output["exit_code"] == 0
    assert "universal-ok" in cmd_res.output["stdout"]
    assert runner.verify({}, cmd_res, ctx).passed is True


def test_run_command_blocks_destructive_and_http_rejects_bad_scheme(tmp_path: Path) -> None:
    ctx = ExecutionContext(task_id="u2", step_id="s2", approved_roots=[tmp_path], artifacts_dir=tmp_path)
    runner = RunCommandCapability()
    with pytest.raises(SecurityViolationError):
        runner.execute({"directory": str(tmp_path), "argv": ["format", "C:"]}, ctx)

    http = HttpRequestCapability()
    with pytest.raises(SecurityViolationError):
        http.preview({"url": "file:///etc/passwd"}, ctx)


def test_autonomous_loop_observes_acts_recovers_and_verifies(tmp_path: Path) -> None:
    work = tmp_path / "work"
    work.mkdir()
    (work / "note.txt").write_text("42", encoding="utf-8")

    cfg = Settings(
        data_dir=tmp_path / "data",
        artifacts_dir=tmp_path / "artifacts",
        NEXUS_APPROVED_ROOTS=str(work),
    )
    app = create_app(cfg)

    # Simulate a 3-turn model decision sequence:
    # 1) read note.txt (L0)
    # 2) write result.txt (L2, auto-approved for this test)
    # 3) done
    mock_gateway = MagicMock()
    mock_gateway.generate_json.side_effect = [
        (
            json.dumps(
                {
                    "action": "call",
                    "capability_id": "files.read_text",
                    "title": "Read input note",
                    "params": {"path": str(work / "note.txt"), "directory": str(work)},
                }
            ),
            "mock_llm",
        ),
        (
            json.dumps(
                {
                    "action": "call",
                    "capability_id": "files.write_text",
                    "title": "Write summary output",
                    "params": {"path": str(work / "result.txt"), "directory": str(work), "content": "Verified: 42"},
                }
            ),
            "mock_llm",
        ),
        (json.dumps({"action": "done", "summary": "Read input and wrote verified result."}), "mock_llm"),
    ]

    loop = AutonomousAgentLoop(
        db=app.state.db,
        registry=build_registry(),
        gateway=mock_gateway,
        policy=PolicyEngine(),
        artifacts_dir=cfg.artifacts_dir,
    )
    task_id = loop.run(
        goal="Read note.txt and write Verified: 42 to result.txt",
        root_path=str(work),
        approved_roots=[work.resolve()],
        auto_approve_l2=True,
        max_steps=6,
    )

    assert (work / "result.txt").read_text(encoding="utf-8") == "Verified: 42"
    with app.state.db.session() as session:
        task = session.get(Task, task_id)
        assert task is not None
        assert task.status == TaskStatus.COMPLETED.value
        assert task.summary_json["completed_steps"] == 2
        assert task.summary_json["failed_steps"] == 0


def test_autonomous_loop_gates_unapproved_l2_step(tmp_path: Path) -> None:
    work = tmp_path / "work"
    work.mkdir()
    cfg = Settings(
        data_dir=tmp_path / "data",
        artifacts_dir=tmp_path / "artifacts",
        NEXUS_APPROVED_ROOTS=str(work),
    )
    app = create_app(cfg)

    mock_gateway = MagicMock()
    mock_gateway.generate_json.return_value = (
        json.dumps(
            {
                "action": "call",
                "capability_id": "files.write_text",
                "title": "Create output file",
                "params": {"path": str(work / "gated.txt"), "directory": str(work), "content": "should wait"},
            }
        ),
        "mock_llm",
    )

    loop = AutonomousAgentLoop(
        db=app.state.db,
        registry=build_registry(),
        gateway=mock_gateway,
        policy=PolicyEngine(),
        artifacts_dir=cfg.artifacts_dir,
    )
    task_id = loop.run(
        goal="Create gated.txt",
        root_path=str(work),
        approved_roots=[work.resolve()],
        auto_approve_l2=False,
    )
    assert not (work / "gated.txt").exists()
    with app.state.db.session() as session:
        task = session.get(Task, task_id)
        assert task is not None
        assert task.status == TaskStatus.AWAITING_APPROVAL.value
