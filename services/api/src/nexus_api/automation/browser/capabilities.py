from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse

from nexus_api.capabilities.base import (
    Capability,
    CapabilityResult,
    CapabilitySpec,
    ExecutionContext,
    VerificationCheck,
)
from nexus_api.core.enums import RiskLevel
from nexus_api.security.paths import SecurityViolationError, resolve_confined_path, sanitize_filename

_ALLOWED_SCHEMES = {"http", "https"}


def _validate_url(url: str) -> str:
    parsed = urlparse(url.strip())
    if parsed.scheme.lower() not in _ALLOWED_SCHEMES or not parsed.netloc:
        raise SecurityViolationError(f"Only http:// and https:// URLs are permitted; got '{url}'.")
    return url.strip()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _unique_dest(dest: Path) -> Path:
    if not dest.exists():
        return dest
    counter = 1
    while True:
        candidate = dest.with_name(f"{dest.stem}_{counter}{dest.suffix}")
        if not candidate.exists():
            return candidate
        counter += 1


def _detect_security_gate(page_text: str) -> str | None:
    lower = page_text.lower()
    if any(marker in lower for marker in ("captcha", "verify you are human", "are you a robot", "two-factor authentication")):
        return "Detected a CAPTCHA/MFA security gate. NEXUS never bypasses security challenges."
    return None


class BrowserInspectPageCapability(Capability):
    spec = CapabilitySpec(
        id="browser.inspect_page",
        name="Inspect Webpage (Playwright)",
        description="Navigate to an authorized URL, extract title, headings, links, and form fields, and capture screenshot evidence.",
        risk_level=RiskLevel.L0,
        timeout_seconds=60,
        requires_root_path=False,
        category="browser",
        input_schema={
            "type": "object",
            "properties": {
                "url": {"type": "string"},
                "capture_screenshot": {"type": "boolean", "default": True},
            },
            "required": ["url"],
        },
    )

    def preview(self, params: dict[str, Any], ctx: ExecutionContext) -> dict[str, Any]:
        url = _validate_url(str(params["url"]))
        return {"action": "browser_inspect_read_only", "url": url}

    def execute(self, params: dict[str, Any], ctx: ExecutionContext) -> CapabilityResult:
        from playwright.sync_api import sync_playwright

        url = _validate_url(str(params["url"]))
        capture = bool(params.get("capture_screenshot", True))
        artifacts: list[dict[str, str]] = []
        screenshot_path: str | None = None

        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            try:
                page = browser.new_page(viewport={"width": 1280, "height": 800})
                page.goto(url, wait_until="domcontentloaded", timeout=30000)
                page.wait_for_load_state("networkidle", timeout=10000)
                title = page.title()
                body_text = page.locator("body").inner_text(timeout=5000)
                gate = _detect_security_gate(body_text)

                headings = page.locator("h1, h2, h3").all_inner_texts()[:20]
                links = page.eval_on_selector_all(
                    "a[href]",
                    "els => els.slice(0, 50).map(e => ({text: (e.innerText || '').trim(), href: e.href}))",
                )
                inputs = page.eval_on_selector_all(
                    "input, textarea, select",
                    "els => els.slice(0, 30).map(e => ({tag: e.tagName.toLowerCase(), name: e.name || '', type: e.type || '', placeholder: e.placeholder || ''}))",
                )

                if capture:
                    ctx.artifacts_dir.mkdir(parents=True, exist_ok=True)
                    shot = ctx.artifacts_dir / f"inspect_{ctx.task_id}.png"
                    page.screenshot(path=str(shot), full_page=True)
                    screenshot_path = str(shot)
                    artifacts.append({"name": shot.name, "kind": "screenshot", "path": screenshot_path})

                return CapabilityResult(
                    output={
                        "url": page.url,
                        "title": title,
                        "headings": [h.strip() for h in headings if h.strip()],
                        "link_count": len(links),
                        "links": links,
                        "form_fields": inputs,
                        "text_excerpt": body_text[:1000],
                        "security_gate": gate,
                        "screenshot_path": screenshot_path,
                    },
                    summary=f"Inspected '{title or url}' ({len(links)} links, {len(inputs)} form fields).",
                    artifacts=artifacts,
                )
            finally:
                browser.close()

    def verify(self, params: dict[str, Any], result: CapabilityResult, ctx: ExecutionContext) -> VerificationCheck:
        shot = result.output.get("screenshot_path")
        shot_ok = True if not shot else Path(str(shot)).exists()
        passed = bool(result.output.get("url")) and shot_ok
        return VerificationCheck(
            verifier="browser.page_loaded_and_evidence_saved",
            passed=passed,
            evidence={
                "final_url": result.output.get("url"),
                "title": result.output.get("title"),
                "screenshot_exists": shot_ok,
                "security_gate": result.output.get("security_gate"),
            },
        )


class BrowserDownloadFilesCapability(Capability):
    spec = CapabilitySpec(
        id="browser.download_files",
        name="Download Files from Webpage",
        description="Locate matching downloadable links on an authorized page and save them safely into an approved directory.",
        risk_level=RiskLevel.L2,
        timeout_seconds=120,
        requires_root_path=True,
        category="browser",
        input_schema={
            "type": "object",
            "properties": {
                "url": {"type": "string"},
                "directory": {"type": "string"},
                "extensions": {"type": "array", "items": {"type": "string"}, "default": [".pdf"]},
            },
            "required": ["url", "directory"],
        },
    )

    def preview(self, params: dict[str, Any], ctx: ExecutionContext) -> dict[str, Any]:
        url = _validate_url(str(params["url"]))
        target = resolve_confined_path(params["directory"], ctx.approved_roots)
        return {
            "action": "browser_download_files",
            "url": url,
            "destination_directory": str(target),
            "extensions": params.get("extensions", [".pdf"]),
        }

    def execute(self, params: dict[str, Any], ctx: ExecutionContext) -> CapabilityResult:
        from playwright.sync_api import sync_playwright

        url = _validate_url(str(params["url"]))
        target = resolve_confined_path(params["directory"], ctx.approved_roots)
        target.mkdir(parents=True, exist_ok=True)
        exts = [e.lower() if e.startswith(".") else f".{e.lower()}" for e in (params.get("extensions") or [".pdf"])]

        downloaded: list[dict[str, Any]] = []
        errors: list[dict[str, str]] = []
        artifacts: list[dict[str, str]] = []

        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            try:
                context = browser.new_context(accept_downloads=True)
                page = context.new_page()
                page.goto(url, wait_until="domcontentloaded", timeout=30000)

                raw_links: list[dict[str, str]] = page.eval_on_selector_all(
                    "a[href]",
                    "els => els.map(e => ({text: (e.innerText || '').trim(), href: e.getAttribute('href') || ''}))",
                )
                matching = [
                    urljoin(page.url, item["href"])
                    for item in raw_links
                    if any(urlparse(urljoin(page.url, item["href"])).path.lower().endswith(ext) for ext in exts)
                ]
                unique_urls = list(dict.fromkeys(matching))

                for file_url in unique_urls:
                    try:
                        resp = context.request.get(file_url, timeout=30000)
                        if not resp.ok:
                            errors.append({"url": file_url, "error": f"HTTP {resp.status}"})
                            continue
                        raw_name = Path(urlparse(file_url).path).name or "download.bin"
                        dest = _unique_dest(resolve_confined_path(target / sanitize_filename(raw_name), ctx.approved_roots))
                        body = resp.body()
                        dest.write_bytes(body)
                        downloaded.append(
                            {
                                "url": file_url,
                                "path": str(dest),
                                "name": dest.name,
                                "size": len(body),
                                "sha256": _sha256_file(dest),
                            }
                        )
                    except Exception as exc:
                        errors.append({"url": file_url, "error": str(exc)})

                ctx.artifacts_dir.mkdir(parents=True, exist_ok=True)
                shot = ctx.artifacts_dir / f"download_{ctx.task_id}.png"
                page.screenshot(path=str(shot), full_page=True)
                artifacts.append({"name": shot.name, "kind": "screenshot", "path": str(shot)})

                return CapabilityResult(
                    output={
                        "url": page.url,
                        "directory": str(target),
                        "matched_links": len(unique_urls),
                        "downloaded_count": len(downloaded),
                        "downloaded": downloaded,
                        "errors": errors,
                        "screenshot_path": str(shot),
                    },
                    summary=f"Downloaded {len(downloaded)} file(s) from {url} into {target.name}.",
                    artifacts=artifacts,
                )
            finally:
                browser.close()

    def verify(self, params: dict[str, Any], result: CapabilityResult, ctx: ExecutionContext) -> VerificationCheck:
        downloaded = result.output.get("downloaded", [])
        verified = 0
        for item in downloaded:
            p = Path(item["path"])
            if p.exists() and p.stat().st_size == item["size"] and _sha256_file(p) == item["sha256"]:
                verified += 1
        passed = verified == len(downloaded) and len(result.output.get("errors", [])) == 0
        return VerificationCheck(
            verifier="browser.downloads_verified_sha256",
            passed=passed,
            evidence={"verified_count": verified, "downloaded_count": len(downloaded), "errors": len(result.output.get("errors", []))},
        )


class BrowserFillFormDraftCapability(Capability):
    spec = CapabilitySpec(
        id="browser.fill_form_draft",
        name="Fill Web Form (Draft Only)",
        description="Fill form fields using semantic labels/names and capture screenshot evidence WITHOUT submitting the form.",
        risk_level=RiskLevel.L3,
        timeout_seconds=60,
        requires_root_path=False,
        category="browser",
        input_schema={
            "type": "object",
            "properties": {
                "url": {"type": "string"},
                "fields": {"type": "object", "additionalProperties": {"type": "string"}},
            },
            "required": ["url", "fields"],
        },
    )

    def preview(self, params: dict[str, Any], ctx: ExecutionContext) -> dict[str, Any]:
        url = _validate_url(str(params["url"]))
        fields = dict(params.get("fields") or {})
        return {
            "action": "browser_fill_form_draft_no_submit",
            "url": url,
            "field_names": list(fields.keys()),
        }

    def execute(self, params: dict[str, Any], ctx: ExecutionContext) -> CapabilityResult:
        from playwright.sync_api import sync_playwright

        url = _validate_url(str(params["url"]))
        fields: dict[str, str] = {str(k): str(v) for k, v in (params.get("fields") or {}).items()}
        filled: dict[str, str] = {}
        missing: list[str] = []

        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            try:
                page = browser.new_page(viewport={"width": 1280, "height": 800})
                page.goto(url, wait_until="domcontentloaded", timeout=30000)

                gate = _detect_security_gate(page.locator("body").inner_text(timeout=5000))
                if gate:
                    raise RuntimeError(gate)

                for key, val in fields.items():
                    locator = page.locator(f'[name="{key}"], #{key}').first
                    if locator.count() == 0:
                        locator = page.get_by_label(key, exact=False).first
                    if locator.count() == 0:
                        locator = page.get_by_placeholder(key, exact=False).first
                    if locator.count() == 0:
                        missing.append(key)
                        continue
                    locator.fill(val)
                    filled[key] = locator.input_value()

                ctx.artifacts_dir.mkdir(parents=True, exist_ok=True)
                shot = ctx.artifacts_dir / f"form_draft_{ctx.task_id}.png"
                page.screenshot(path=str(shot), full_page=True)

                return CapabilityResult(
                    output={
                        "url": page.url,
                        "submitted": False,
                        "filled": filled,
                        "missing_fields": missing,
                        "screenshot_path": str(shot),
                    },
                    summary=f"Filled {len(filled)}/{len(fields)} form field(s) in draft mode (not submitted).",
                    artifacts=[{"name": shot.name, "kind": "screenshot", "path": str(shot)}],
                )
            finally:
                browser.close()

    def verify(self, params: dict[str, Any], result: CapabilityResult, ctx: ExecutionContext) -> VerificationCheck:
        requested = {str(k): str(v) for k, v in (params.get("fields") or {}).items()}
        filled = result.output.get("filled", {})
        all_matched = all(filled.get(k) == v for k, v in requested.items())
        shot_exists = Path(str(result.output.get("screenshot_path", ""))).exists()
        not_submitted = result.output.get("submitted") is False
        return VerificationCheck(
            verifier="browser.form_draft_values_and_screenshot",
            passed=all_matched and shot_exists and not_submitted,
            evidence={
                "matched_fields": len(filled),
                "requested_fields": len(requested),
                "missing_fields": result.output.get("missing_fields", []),
                "screenshot_exists": shot_exists,
                "submitted": result.output.get("submitted"),
            },
        )
