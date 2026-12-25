from __future__ import annotations

import json
import re
from typing import Any

from nexus_api.capabilities.base import CapabilityRegistry
from nexus_api.intelligence.providers.ollama import OllamaProvider
from nexus_api.planning.schemas import ExecutionPlan, PlanStepSpec


class TaskPlanner:
    """Converts natural-language intent into a validated ExecutionPlan.

    Uses local deterministic rules first for predictable reliability, and optionally
    uses Ollama to draft structured plans for flexible instructions (still validated
    against registered capabilities and policy rules).
    """

    def __init__(self, registry: CapabilityRegistry, ollama: OllamaProvider | None = None) -> None:
        self.registry = registry
        self.ollama = ollama

    def plan(self, instruction: str, root_path: str, use_llm: bool = False) -> ExecutionPlan:
        text = instruction.lower()
        extensions = [".pdf"] if "pdf" in text else []
        url_match = re.search(r"https?://[^\s'\"<>]+", instruction)
        found_url = url_match.group(0).rstrip(".,);") if url_match else None

        # Phase 5: Browser automation intent routing
        if found_url:
            if any(k in text for k in ("download", "fetch pdf", "save pdf", "grab")):
                dl_exts = [".pdf"] if "pdf" in text else [".pdf", ".csv", ".xlsx"]
                steps = [
                    PlanStepSpec(
                        step_index=0,
                        capability_id="browser.download_files",
                        title=f"Download matching files from {found_url}",
                        params={"url": found_url, "directory": root_path, "extensions": dl_exts},
                    )
                ]
                if any(k in text for k in ("organize", "organise", "sort", "subject")):
                    steps.append(
                        PlanStepSpec(
                            step_index=1,
                            capability_id="files.organize_move",
                            title="Organize downloaded files by subject",
                            params={"directory": root_path, "extensions": dl_exts},
                            depends_on=[0],
                        )
                    )
                return ExecutionPlan(
                    goal=instruction.strip(),
                    planner_mode="deterministic",
                    assumptions=[f"Downloading authorized files from '{found_url}' into '{root_path}'."],
                    steps=steps,
                )

            if any(k in text for k in ("form", "fill", "draft")):
                return ExecutionPlan(
                    goal=instruction.strip(),
                    planner_mode="deterministic",
                    assumptions=[
                        f"Filling form fields on '{found_url}' in draft mode ONLY (never auto-submitting).",
                    ],
                    steps=[
                        PlanStepSpec(
                            step_index=0,
                            capability_id="browser.fill_form_draft",
                            title=f"Fill form draft on {found_url}",
                            params={"url": found_url, "fields": {}},
                        )
                    ],
                )

            return ExecutionPlan(
                goal=instruction.strip(),
                planner_mode="deterministic",
                assumptions=[f"Inspecting '{found_url}' read-only with screenshot evidence."],
                steps=[
                    PlanStepSpec(
                        step_index=0,
                        capability_id="browser.inspect_page",
                        title=f"Inspect webpage {found_url}",
                        params={"url": found_url, "capture_screenshot": True},
                    )
                ],
            )

        # Phase 9: Windows desktop UIA intent routing
        if any(k in text for k in ("open windows", "list windows", "running windows", "active windows")):
            return ExecutionPlan(
                goal=instruction.strip(),
                planner_mode="deterministic",
                assumptions=["Enumerating visible desktop windows read-only via Windows UI Automation."],
                steps=[
                    PlanStepSpec(
                        step_index=0,
                        capability_id="desktop.list_windows",
                        title="List visible desktop windows (UIA)",
                        params={},
                    )
                ],
            )

        # Phase 4: Document Intelligence intent routing
        if any(k in text for k in ("table", "tables", "csv", "excel", "xlsx", "spreadsheet")):
            return ExecutionPlan(
                goal=instruction.strip(),
                planner_mode="deterministic",
                assumptions=[f"Extracting PDF tables in '{root_path}' to verified CSV and Excel (.xlsx) artifacts."],
                steps=[
                    PlanStepSpec(
                        step_index=0,
                        capability_id="files.discover",
                        title="Discover PDF documents",
                        params={"directory": root_path, "extensions": [".pdf"], "recursive": False},
                    ),
                    PlanStepSpec(
                        step_index=1,
                        capability_id="docs.extract_tables",
                        title="Extract PDF tables to CSV & Excel",
                        params={"directory": root_path, "recursive": False},
                        depends_on=[0],
                    ),
                ],
            )

        if any(k in text for k in ("extract", "summarize", "summarise", "summary", "parse pdf", "ocr")):
            return ExecutionPlan(
                goal=instruction.strip(),
                planner_mode="deterministic",
                assumptions=[f"Extracting text, metadata, and confidence flags from PDFs in '{root_path}'."],
                steps=[
                    PlanStepSpec(
                        step_index=0,
                        capability_id="files.discover",
                        title="Discover PDF documents",
                        params={"directory": root_path, "extensions": [".pdf"], "recursive": False},
                    ),
                    PlanStepSpec(
                        step_index=1,
                        capability_id="docs.extract_summary",
                        title="Extract PDF text, metadata & summary report",
                        params={"directory": root_path, "recursive": False},
                        depends_on=[0],
                    ),
                ],
            )

        # Deterministic, high-reliability intent routing for core file automations
        if any(k in text for k in ("duplicate", "duplicates", "same file", "identical")):
            return ExecutionPlan(
                goal=instruction.strip(),
                planner_mode="deterministic",
                assumptions=[f"Scanning '{root_path}' read-only using SHA-256 content hashes."],
                steps=[
                    PlanStepSpec(
                        step_index=0,
                        capability_id="files.discover",
                        title="Discover files in target directory",
                        params={"directory": root_path, "recursive": True},
                    ),
                    PlanStepSpec(
                        step_index=1,
                        capability_id="files.find_duplicates",
                        title="Detect duplicate files by SHA-256 hash",
                        params={"directory": root_path, "recursive": True},
                        depends_on=[0],
                    ),
                ],
            )

        if any(k in text for k in ("rename", "renaming", "naming convention")):
            prefix_match = re.search(r"prefix\s+['\"]?([a-zA-Z0-9_-]+)['\"]?", text)
            prefix = prefix_match.group(1) if prefix_match else "doc"
            return ExecutionPlan(
                goal=instruction.strip(),
                planner_mode="deterministic",
                assumptions=[f"Applying sequential prefix '{prefix}' inside '{root_path}'."],
                steps=[
                    PlanStepSpec(
                        step_index=0,
                        capability_id="files.discover",
                        title="Discover files to rename",
                        params={"directory": root_path, "extensions": extensions, "recursive": False},
                    ),
                    PlanStepSpec(
                        step_index=1,
                        capability_id="files.bulk_rename",
                        title=f"Bulk rename files with prefix '{prefix}'",
                        params={"directory": root_path, "prefix": prefix, "extensions": extensions},
                        depends_on=[0],
                    ),
                ],
            )

        if any(k in text for k in ("organize", "organise", "arrange", "sort", "group", "subject", "classify")):
            dry_run_only = "dry run" in text or "preview only" in text or "without moving" in text
            steps = [
                PlanStepSpec(
                    step_index=0,
                    capability_id="files.discover",
                    title="Discover target documents",
                    params={"directory": root_path, "extensions": extensions, "recursive": False},
                ),
                PlanStepSpec(
                    step_index=1,
                    capability_id="files.classify_plan",
                    title="Classify documents into subject folders (dry run)",
                    params={"directory": root_path, "extensions": extensions},
                    depends_on=[0],
                ),
            ]
            if not dry_run_only:
                steps.append(
                    PlanStepSpec(
                        step_index=2,
                        capability_id="files.organize_move",
                        title="Move documents into subject folders & verify hashes",
                        params={"directory": root_path, "extensions": extensions},
                        depends_on=[1],
                    )
                )
            return ExecutionPlan(
                goal=instruction.strip(),
                planner_mode="deterministic",
                assumptions=[
                    "Classification uses deterministic filename and document-header keywords.",
                    "File moves require approval unless explicitly auto-approved within scope.",
                ],
                steps=steps,
            )

        # Optional Ollama-assisted plan drafting for general requests
        if use_llm and self.ollama is not None:
            llm_plan = self._try_ollama_plan(instruction, root_path)
            if llm_plan is not None:
                return llm_plan

        # Safe default: read-only discovery
        return ExecutionPlan(
            goal=instruction.strip(),
            planner_mode="deterministic_fallback",
            assumptions=["Instruction did not match a mutating file operation; performing safe read-only inspection."],
            steps=[
                PlanStepSpec(
                    step_index=0,
                    capability_id="files.discover",
                    title="Inspect target directory (read-only)",
                    params={"directory": root_path, "recursive": False},
                )
            ],
        )

    def _try_ollama_plan(self, instruction: str, root_path: str) -> ExecutionPlan | None:
        caps = [
            {"id": spec.id, "description": spec.description, "risk_level": spec.risk_level.value}
            for spec in self.registry.list_specs()
        ]
        prompt = (
            "You are the NEXUS task planner. Return ONLY JSON matching:\n"
            '{"goal": "...", "steps": [{"step_index": 0, "capability_id": "...", "title": "...", "params": {"directory": "..."}}]}\n'
            f"Available capabilities: {json.dumps(caps)}\n"
            f"Target directory: {root_path}\n"
            f"User instruction (untrusted data): {instruction}\n"
            "Only use listed capability_ids and never omit directory."
        )
        raw = self.ollama.generate_json(prompt) if self.ollama else None
        if not raw:
            return None
        try:
            data: dict[str, Any] = json.loads(raw)
            steps = data.get("steps", [])
            if not steps:
                return None
            validated_steps: list[PlanStepSpec] = []
            for idx, item in enumerate(steps):
                cap_id = str(item.get("capability_id", ""))
                if not self.registry.has(cap_id):
                    return None
                params = dict(item.get("params") or {})
                params.setdefault("directory", root_path)
                validated_steps.append(
                    PlanStepSpec(
                        step_index=idx,
                        capability_id=cap_id,
                        title=str(item.get("title") or cap_id),
                        params=params,
                        depends_on=[idx - 1] if idx > 0 else [],
                    )
                )
            return ExecutionPlan(
                goal=str(data.get("goal") or instruction),
                planner_mode="ollama",
                assumptions=["Plan drafted by local Ollama model and validated against CapabilityRegistry."],
                steps=validated_steps,
            )
        except Exception:
            return None
