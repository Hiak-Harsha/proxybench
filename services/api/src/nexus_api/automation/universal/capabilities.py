from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
from nexus_api.capabilities.base import (
    Capability,
    CapabilityResult,
    CapabilitySpec,
    ExecutionContext,
    VerificationCheck,
)
from nexus_api.core.enums import RiskLevel
from nexus_api.security.paths import SecurityViolationError, resolve_confined_path

_BLOCKED_CMD_PATTERNS = re.compile(
    r"(\brm\s+-rf\s+[/\\]|\bformat\s+[a-z]:|\bshutdown\b|\breboot\b|\breg\s+delete\b|\bbcdedit\b|\bdiskpart\b|\bmkfs\b)",
    re.IGNORECASE,
)


def _validate_http_url(url: str) -> str:
    parsed = urlparse(url.strip())
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        raise SecurityViolationError(f"Only http:// and https:// URLs are permitted; got '{url}'.")
    return url.strip()


class ReadTextFileCapability(Capability):
    spec = CapabilitySpec(
        id="files.read_text",
        name="Read Text File",
        description="Read text, code, JSON, CSV, or logs from a file inside an approved root directory.",
        risk_level=RiskLevel.L0,
        category="files",
        input_schema={
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "directory": {"type": "string"},
                "max_chars": {"type": "integer", "default": 8000},
            },
            "required": ["path", "directory"],
        },
    )

    def preview(self, params: dict[str, Any], ctx: ExecutionContext) -> dict[str, Any]:
        target = resolve_confined_path(params["path"], ctx.approved_roots)
        return {"action": "read_text", "path": str(target)}

    def execute(self, params: dict[str, Any], ctx: ExecutionContext) -> CapabilityResult:
        target = resolve_confined_path(params["path"], ctx.approved_roots)
        if not target.exists() or not target.is_file():
            raise FileNotFoundError(f"File not found: {target}")
        max_chars = min(int(params.get("max_chars", 8000)), 50000)
        content = target.read_text(encoding="utf-8", errors="replace")
        return CapabilityResult(
            output={
                "path": str(target),
                "total_chars": len(content),
                "truncated": len(content) > max_chars,
                "content": content[:max_chars],
            },
            summary=f"Read {min(len(content), max_chars)} chars from {target.name}.",
        )

    def verify(self, params: dict[str, Any], result: CapabilityResult, ctx: ExecutionContext) -> VerificationCheck:
        p = Path(str(result.output.get("path", "")))
        return VerificationCheck(
            verifier="files.read_verified",
            passed=p.exists() and isinstance(result.output.get("content"), str),
            evidence={"path": str(p), "total_chars": result.output.get("total_chars", 0)},
        )


class WriteTextFileCapability(Capability):
    spec = CapabilitySpec(
        id="files.write_text",
        name="Write Text File",
        description="Create or overwrite a text, markdown, JSON, CSV, or code file inside an approved root directory.",
        risk_level=RiskLevel.L2,
        category="files",
        input_schema={
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "directory": {"type": "string"},
                "content": {"type": "string"},
            },
            "required": ["path", "directory", "content"],
        },
    )

    def preview(self, params: dict[str, Any], ctx: ExecutionContext) -> dict[str, Any]:
        target = resolve_confined_path(params["path"], ctx.approved_roots)
        content = str(params.get("content", ""))
        return {"action": "write_text", "path": str(target), "chars": len(content), "preview": content[:300]}

    def execute(self, params: dict[str, Any], ctx: ExecutionContext) -> CapabilityResult:
        target = resolve_confined_path(params["path"], ctx.approved_roots)
        content = str(params["content"])
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return CapabilityResult(
            output={"path": str(target), "bytes_written": len(content.encode("utf-8"))},
            summary=f"Wrote {len(content)} chars to {target.name}.",
        )

    def verify(self, params: dict[str, Any], result: CapabilityResult, ctx: ExecutionContext) -> VerificationCheck:
        target = Path(str(result.output.get("path", "")))
        expected = str(params.get("content", ""))
        actual_ok = target.exists() and target.read_text(encoding="utf-8") == expected
        return VerificationCheck(
            verifier="files.write_content_verified",
            passed=actual_ok,
            evidence={"path": str(target), "matches_expected": actual_ok},
        )


class HttpRequestCapability(Capability):
    spec = CapabilitySpec(
        id="http.request",
        name="HTTP / REST API Request",
        description="Call an authorized HTTP/HTTPS API endpoint (GET/POST/PUT/PATCH/DELETE) for integration-first automation.",
        risk_level=RiskLevel.L0,
        timeout_seconds=30,
        requires_root_path=False,
        category="integrations",
        input_schema={
            "type": "object",
            "properties": {
                "method": {"type": "string", "default": "GET"},
                "url": {"type": "string"},
                "headers": {"type": "object"},
                "json_body": {"type": "object"},
            },
            "required": ["url"],
        },
    )

    def preview(self, params: dict[str, Any], ctx: ExecutionContext) -> dict[str, Any]:
        url = _validate_http_url(str(params["url"]))
        method = str(params.get("method", "GET")).upper()
        return {"action": "http_request", "method": method, "url": url}

    def execute(self, params: dict[str, Any], ctx: ExecutionContext) -> CapabilityResult:
        url = _validate_http_url(str(params["url"]))
        method = str(params.get("method", "GET")).upper()
        if method not in {"GET", "HEAD", "OPTIONS", "POST", "PUT", "PATCH", "DELETE"}:
            raise ValueError(f"Unsupported HTTP method: {method}")
        headers = {str(k): str(v) for k, v in (params.get("headers") or {}).items()}
        body = params.get("json_body")

        with httpx.Client(timeout=20.0, follow_redirects=True) as client:
            resp = client.request(method, url, headers=headers, json=body)
        return CapabilityResult(
            output={
                "url": str(resp.url),
                "method": method,
                "status_code": resp.status_code,
                "ok": resp.is_success,
                "body_excerpt": resp.text[:4000],
            },
            summary=f"{method} {url} → HTTP {resp.status_code}.",
        )

    def verify(self, params: dict[str, Any], result: CapabilityResult, ctx: ExecutionContext) -> VerificationCheck:
        status = int(result.output.get("status_code", 0))
        return VerificationCheck(
            verifier="http.response_received",
            passed=100 <= status < 600,
            evidence={"status_code": status, "ok": result.output.get("ok")},
        )


class RunCommandCapability(Capability):
    spec = CapabilitySpec(
        id="system.run_command",
        name="Run Controlled Command",
        description=(
            "Execute a constrained command (argv list, no shell=True) inside an approved working directory "
            "with timeout, exit-code verification, and destructive-command blocking."
        ),
        risk_level=RiskLevel.L2,
        timeout_seconds=60,
        requires_root_path=True,
        category="system",
        input_schema={
            "type": "object",
            "properties": {
                "directory": {"type": "string"},
                "argv": {"type": "array", "items": {"type": "string"}},
                "timeout_seconds": {"type": "integer", "default": 30},
            },
            "required": ["directory", "argv"],
        },
    )

    def preview(self, params: dict[str, Any], ctx: ExecutionContext) -> dict[str, Any]:
        cwd = resolve_confined_path(params["directory"], ctx.approved_roots)
        argv = [str(a) for a in (params.get("argv") or [])]
        return {"action": "run_command", "cwd": str(cwd), "argv": argv}

    def execute(self, params: dict[str, Any], ctx: ExecutionContext) -> CapabilityResult:
        cwd = resolve_confined_path(params["directory"], ctx.approved_roots)
        argv = [str(a) for a in (params.get("argv") or [])]
        if not argv:
            raise ValueError("argv must be a non-empty list of strings.")

        joined = " ".join(argv)
        if _BLOCKED_CMD_PATTERNS.search(joined):
            raise SecurityViolationError(f"Command blocked by destructive-command policy: {argv[0]}")

        timeout = min(int(params.get("timeout_seconds", 30)), 120)
        proc = subprocess.run(
            argv,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=False,
            env={**os.environ},
        )
        return CapabilityResult(
            output={
                "argv": argv,
                "cwd": str(cwd),
                "exit_code": proc.returncode,
                "stdout": proc.stdout[:6000],
                "stderr": proc.stderr[:3000],
            },
            summary=f"Ran '{argv[0]}' (exit={proc.returncode}).",
        )

    def verify(self, params: dict[str, Any], result: CapabilityResult, ctx: ExecutionContext) -> VerificationCheck:
        code = result.output.get("exit_code")
        return VerificationCheck(
            verifier="system.exit_code_zero",
            passed=code == 0,
            evidence={"exit_code": code, "stderr_excerpt": str(result.output.get("stderr", ""))[:300]},
        )


class BrowserRunStepsCapability(Capability):
    """Universal multi-step headless Playwright runner (no focus stealing)."""

    spec = CapabilitySpec(
        id="browser.run_steps",
        name="Run Multi-Step Browser Workflow",
        description=(
            "Execute a sequence of headless Playwright steps (goto, click, fill, press, wait_for, "
            "extract_text, screenshot) on any authorized website without stealing focus."
        ),
        risk_level=RiskLevel.L2,
        timeout_seconds=90,
        requires_root_path=False,
        category="browser",
        input_schema={
            "type": "object",
            "properties": {
                "steps": {
                    "type": "array",
                    "items": {"type": "object"},
                },
            },
            "required": ["steps"],
        },
    )

    def preview(self, params: dict[str, Any], ctx: ExecutionContext) -> dict[str, Any]:
        steps = list(params.get("steps") or [])
        return {"action": "browser_run_steps_headless", "step_count": len(steps), "steps": steps[:15]}

    def execute(self, params: dict[str, Any], ctx: ExecutionContext) -> CapabilityResult:
        from playwright.sync_api import sync_playwright

        steps: list[dict[str, Any]] = list(params.get("steps") or [])
        if not steps:
            raise ValueError("steps must be non-empty.")

        logs: list[dict[str, Any]] = []
        extracted: dict[str, str] = {}
        artifacts: list[dict[str, str]] = []

        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            try:
                page = browser.new_page(viewport={"width": 1280, "height": 800})
                for idx, step in enumerate(steps):
                    op = str(step.get("op", "")).lower()
                    if op == "goto":
                        url = _validate_http_url(str(step["url"]))
                        page.goto(url, wait_until="domcontentloaded", timeout=30000)
                        logs.append({"step": idx, "op": op, "url": page.url, "title": page.title()})
                    elif op == "click":
                        page.locator(str(step["selector"])).first.click(timeout=10000)
                        logs.append({"step": idx, "op": op, "selector": step["selector"]})
                    elif op == "fill":
                        page.locator(str(step["selector"])).first.fill(str(step.get("value", "")), timeout=10000)
                        logs.append({"step": idx, "op": op, "selector": step["selector"]})
                    elif op == "press":
                        page.keyboard.press(str(step.get("key", "Enter")))
                        logs.append({"step": idx, "op": op, "key": step.get("key", "Enter")})
                    elif op == "wait_for":
                        page.locator(str(step["selector"])).first.wait_for(timeout=10000)
                        logs.append({"step": idx, "op": op, "selector": step["selector"]})
                    elif op == "extract_text":
                        sel = str(step.get("selector", "body"))
                        key = str(step.get("as", f"text_{idx}"))
                        extracted[key] = page.locator(sel).first.inner_text(timeout=10000)[:4000]
                        logs.append({"step": idx, "op": op, "key": key, "chars": len(extracted[key])})
                    elif op == "screenshot":
                        ctx.artifacts_dir.mkdir(parents=True, exist_ok=True)
                        shot = ctx.artifacts_dir / f"browser_steps_{ctx.task_id}_{idx}.png"
                        page.screenshot(path=str(shot), full_page=True)
                        artifacts.append({"name": shot.name, "kind": "screenshot", "path": str(shot)})
                        logs.append({"step": idx, "op": op, "path": str(shot)})
                    else:
                        raise ValueError(f"Unsupported browser step op: {op}")

                return CapabilityResult(
                    output={
                        "final_url": page.url,
                        "final_title": page.title(),
                        "executed_steps": len(logs),
                        "logs": logs,
                        "extracted": extracted,
                    },
                    summary=f"Executed {len(logs)} headless browser step(s) ending at '{page.title() or page.url}'.",
                    artifacts=artifacts,
                )
            finally:
                browser.close()

    def verify(self, params: dict[str, Any], result: CapabilityResult, ctx: ExecutionContext) -> VerificationCheck:
        expected = len(list(params.get("steps") or []))
        executed = int(result.output.get("executed_steps", 0))
        return VerificationCheck(
            verifier="browser.all_steps_executed",
            passed=executed == expected and executed > 0,
            evidence={"executed_steps": executed, "expected_steps": expected, "final_url": result.output.get("final_url")},
        )
