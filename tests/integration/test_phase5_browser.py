import functools
import threading
from collections.abc import Generator
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from nexus_api.automation.browser.capabilities import (
    BrowserFillFormDraftCapability,
    _validate_url,
)
from nexus_api.capabilities.base import ExecutionContext
from nexus_api.core.config import Settings
from nexus_api.core.enums import TaskStatus
from nexus_api.main import create_app
from nexus_api.security.paths import SecurityViolationError


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args) -> None:  # noqa: A002
        pass


@pytest.fixture
def local_site(tmp_path: Path) -> Generator[str, None, None]:
    site_dir = tmp_path / "site"
    site_dir.mkdir()
    (site_dir / "lecture_ml.pdf").write_bytes(b"%PDF-1.4\nDeep learning notes\n%%EOF")
    (site_dir / "index.html").write_text(
        """<!doctype html>
        <html>
          <head><title>NEXUS Test Portal</title></head>
          <body>
            <h1>Course Materials</h1>
            <a href="lecture_ml.pdf">Download ML Lecture PDF</a>
            <form>
              <label for="student_name">Student Name</label>
              <input id="student_name" name="student_name" type="text" />
              <label for="email">Email</label>
              <input id="email" name="email" type="email" />
              <button type="submit">Submit</button>
            </form>
          </body>
        </html>""",
        encoding="utf-8",
    )
    handler = functools.partial(_QuietHandler, directory=str(site_dir))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        server.server_close()


def test_browser_rejects_non_http_schemes() -> None:
    with pytest.raises(SecurityViolationError):
        _validate_url("file:///C:/Windows/System32/drivers/etc/hosts")
    with pytest.raises(SecurityViolationError):
        _validate_url("javascript:alert(1)")


def test_browser_inspect_and_download_verified(tmp_path: Path, local_site: str) -> None:
    dl_dir = tmp_path / "downloads"
    dl_dir.mkdir()
    cfg = Settings(
        data_dir=tmp_path / "data",
        artifacts_dir=tmp_path / "artifacts",
        NEXUS_APPROVED_ROOTS=str(dl_dir),
    )
    client = TestClient(create_app(cfg))

    # 1. Inspect webpage (L0 — auto executes)
    insp = client.post(
        "/api/v1/tasks",
        json={"instruction": f"Inspect webpage {local_site}/index.html", "root_path": str(dl_dir)},
    )
    assert insp.status_code == 200
    t_insp = insp.json()
    assert t_insp["status"] == TaskStatus.COMPLETED.value
    assert t_insp["steps"][0]["output"]["title"] == "NEXUS Test Portal"
    assert len(t_insp["artifacts"]) == 1
    assert t_insp["artifacts"][0]["kind"] == "screenshot"

    # 2. Download PDF (L2 — gated by approval)
    dl = client.post(
        "/api/v1/tasks",
        json={"instruction": f"Download all PDFs from {local_site}/index.html", "root_path": str(dl_dir)},
    )
    assert dl.status_code == 200
    t_dl = dl.json()
    assert t_dl["status"] == TaskStatus.AWAITING_APPROVAL.value
    approval_id = t_dl["approvals"][0]["id"]

    decided = client.post(
        f"/api/v1/approvals/{approval_id}/decide",
        json={"approved": True, "execute_immediately": True},
    )
    assert decided.status_code == 200
    done = decided.json()["task"]
    assert done["status"] == TaskStatus.COMPLETED.value
    assert all(v["passed"] for v in done["verifications"])
    assert (dl_dir / "lecture_ml.pdf").exists()


def test_browser_fill_form_draft_never_submits(tmp_path: Path, local_site: str) -> None:
    cap = BrowserFillFormDraftCapability()
    ctx = ExecutionContext(
        task_id="draft-test",
        step_id="step-0",
        approved_roots=[tmp_path],
        artifacts_dir=tmp_path / "artifacts",
    )
    params = {
        "url": f"{local_site}/index.html",
        "fields": {"student_name": "Ada Lovelace", "email": "ada@example.org"},
    }
    res = cap.execute(params, ctx)
    ver = cap.verify(params, res, ctx)
    assert ver.passed is True
    assert res.output["submitted"] is False
    assert res.output["filled"]["student_name"] == "Ada Lovelace"
    assert Path(res.output["screenshot_path"]).exists()
