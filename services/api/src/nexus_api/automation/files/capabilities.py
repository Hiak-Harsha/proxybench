from __future__ import annotations

import hashlib
import json
import re
import shutil
from collections import defaultdict
from pathlib import Path
from typing import Any

from nexus_api.automation.files.classifier import classify_document
from nexus_api.capabilities.base import (
    Capability,
    CapabilityResult,
    CapabilitySpec,
    ExecutionContext,
    VerificationCheck,
)
from nexus_api.core.enums import RiskLevel
from nexus_api.security.paths import resolve_confined_path, sanitize_filename


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _unique_destination(dest: Path) -> Path:
    if not dest.exists():
        return dest
    stem = dest.stem
    suffix = dest.suffix
    counter = 1
    while True:
        candidate = dest.with_name(f"{stem}_{counter}{suffix}")
        if not candidate.exists():
            return candidate
        counter += 1


def _iter_files(root: Path, extensions: list[str] | None = None, recursive: bool = False) -> list[Path]:
    allowed_exts = {e.lower() if e.startswith(".") else f".{e.lower()}" for e in (extensions or [])}
    iterator = root.rglob("*") if recursive else root.iterdir()
    files: list[Path] = []
    for entry in sorted(iterator):
        if entry.is_file():
            if not allowed_exts or entry.suffix.lower() in allowed_exts:
                files.append(entry)
    return files


class DiscoverFilesCapability(Capability):
    spec = CapabilitySpec(
        id="files.discover",
        name="Discover Files",
        description="Inspect files inside an approved directory without modifying anything.",
        risk_level=RiskLevel.L0,
        category="files",
        input_schema={
            "type": "object",
            "properties": {
                "directory": {"type": "string"},
                "extensions": {"type": "array", "items": {"type": "string"}},
                "recursive": {"type": "boolean", "default": False},
            },
            "required": ["directory"],
        },
    )

    def preview(self, params: dict[str, Any], ctx: ExecutionContext) -> dict[str, Any]:
        target = resolve_confined_path(params["directory"], ctx.approved_roots)
        return {"action": "read_directory", "directory": str(target), "extensions": params.get("extensions", [])}

    def execute(self, params: dict[str, Any], ctx: ExecutionContext) -> CapabilityResult:
        target = resolve_confined_path(params["directory"], ctx.approved_roots)
        if not target.exists() or not target.is_dir():
            raise FileNotFoundError(f"Directory not found: {target}")
        files = _iter_files(
            target,
            extensions=params.get("extensions"),
            recursive=bool(params.get("recursive", False)),
        )
        items = [
            {
                "name": f.name,
                "path": str(f),
                "size": f.stat().st_size,
                "extension": f.suffix.lower(),
            }
            for f in files
        ]
        return CapabilityResult(
            output={"directory": str(target), "file_count": len(items), "files": items},
            summary=f"Found {len(items)} file(s) in {target.name}.",
        )

    def verify(self, params: dict[str, Any], result: CapabilityResult, ctx: ExecutionContext) -> VerificationCheck:
        target = resolve_confined_path(params["directory"], ctx.approved_roots)
        passed = target.exists() and isinstance(result.output.get("file_count"), int)
        return VerificationCheck(
            verifier="filesystem.directory_exists",
            passed=passed,
            evidence={"directory": str(target), "file_count": result.output.get("file_count", 0)},
        )


class ClassifyPlanCapability(Capability):
    spec = CapabilitySpec(
        id="files.classify_plan",
        name="Classify Documents (Dry Run)",
        description="Classify discovered documents into subject folders without moving files.",
        risk_level=RiskLevel.L1,
        category="files",
        input_schema={
            "type": "object",
            "properties": {
                "directory": {"type": "string"},
                "extensions": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["directory"],
        },
    )

    def preview(self, params: dict[str, Any], ctx: ExecutionContext) -> dict[str, Any]:
        target = resolve_confined_path(params["directory"], ctx.approved_roots)
        return {"action": "classify_dry_run", "directory": str(target)}

    def execute(self, params: dict[str, Any], ctx: ExecutionContext) -> CapabilityResult:
        target = resolve_confined_path(params["directory"], ctx.approved_roots)
        if not target.exists() or not target.is_dir():
            raise FileNotFoundError(f"Directory not found: {target}")

        files = _iter_files(target, extensions=params.get("extensions"), recursive=False)
        moves: list[dict[str, Any]] = []
        subject_counts: dict[str, int] = defaultdict(int)

        for f in files:
            subject, confidence, reason = classify_document(f)
            safe_folder = sanitize_filename(subject)
            dest = target / safe_folder / sanitize_filename(f.name)
            subject_counts[safe_folder] += 1
            moves.append(
                {
                    "source": str(f),
                    "destination": str(dest),
                    "subject": safe_folder,
                    "confidence": confidence,
                    "reason": reason,
                    "sha256": _sha256_file(f),
                }
            )

        return CapabilityResult(
            output={
                "directory": str(target),
                "planned_count": len(moves),
                "subject_counts": dict(subject_counts),
                "moves": moves,
            },
            summary=f"Planned organization for {len(moves)} file(s) across {len(subject_counts)} folder(s).",
        )

    def verify(self, params: dict[str, Any], result: CapabilityResult, ctx: ExecutionContext) -> VerificationCheck:
        moves = result.output.get("moves", [])
        all_sources_exist = all(Path(m["source"]).exists() for m in moves)
        return VerificationCheck(
            verifier="filesystem.plan_consistent",
            passed=all_sources_exist,
            evidence={"planned_count": len(moves), "all_sources_present": all_sources_exist},
        )


class OrganizeMoveCapability(Capability):
    spec = CapabilitySpec(
        id="files.organize_move",
        name="Organize Files into Folders",
        description="Move files into classified subject folders inside the approved directory with SHA-256 verification.",
        risk_level=RiskLevel.L2,
        category="files",
        input_schema={
            "type": "object",
            "properties": {
                "directory": {"type": "string"},
                "extensions": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["directory"],
        },
    )

    def _compute_moves(self, params: dict[str, Any], ctx: ExecutionContext) -> list[dict[str, Any]]:
        for out in ctx.prior_outputs.values():
            if "moves" in out and out.get("directory") == str(
                resolve_confined_path(params["directory"], ctx.approved_roots)
            ):
                return list(out["moves"])
        target = resolve_confined_path(params["directory"], ctx.approved_roots)
        files = _iter_files(target, extensions=params.get("extensions"), recursive=False)
        moves: list[dict[str, Any]] = []
        for f in files:
            subject, confidence, reason = classify_document(f)
            safe_folder = sanitize_filename(subject)
            dest = target / safe_folder / sanitize_filename(f.name)
            moves.append(
                {
                    "source": str(f),
                    "destination": str(dest),
                    "subject": safe_folder,
                    "confidence": confidence,
                    "reason": reason,
                    "sha256": _sha256_file(f),
                }
            )
        return moves

    def preview(self, params: dict[str, Any], ctx: ExecutionContext) -> dict[str, Any]:
        target = resolve_confined_path(params["directory"], ctx.approved_roots)
        files = _iter_files(target, extensions=params.get("extensions"), recursive=False)
        planned = []
        for f in files:
            subject, confidence, _ = classify_document(f)
            planned.append({"file": f.name, "folder": sanitize_filename(subject), "confidence": confidence})
        return {
            "action": "move_files_to_subject_folders",
            "directory": str(target),
            "file_count": len(planned),
            "sample": planned[:20],
        }

    def execute(self, params: dict[str, Any], ctx: ExecutionContext) -> CapabilityResult:
        target = resolve_confined_path(params["directory"], ctx.approved_roots)
        if not target.exists() or not target.is_dir():
            raise FileNotFoundError(f"Directory not found: {target}")

        moves = self._compute_moves(params, ctx)
        moved: list[dict[str, str]] = []
        skipped: list[dict[str, str]] = []

        for item in moves:
            src = resolve_confined_path(item["source"], ctx.approved_roots)
            desired_dest = resolve_confined_path(item["destination"], ctx.approved_roots)
            expected_hash = item.get("sha256")

            # Idempotent reconciliation: if already moved and hash matches, skip re-moving
            if not src.exists() and desired_dest.exists():
                if not expected_hash or _sha256_file(desired_dest) == expected_hash:
                    skipped.append({"source": str(src), "destination": str(desired_dest), "reason": "already_moved"})
                    continue

            if not src.exists():
                skipped.append({"source": str(src), "destination": str(desired_dest), "reason": "source_missing"})
                continue

            desired_dest.parent.mkdir(parents=True, exist_ok=True)
            final_dest = _unique_destination(desired_dest)
            shutil.move(str(src), str(final_dest))
            moved.append(
                {
                    "source": str(src),
                    "destination": str(final_dest),
                    "subject": item.get("subject", "General"),
                    "sha256": expected_hash or _sha256_file(final_dest),
                }
            )

        manifest_path = ctx.artifacts_dir / f"organize_manifest_{ctx.task_id}.json"
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(json.dumps({"moved": moved, "skipped": skipped}, indent=2), encoding="utf-8")

        return CapabilityResult(
            output={"directory": str(target), "moved_count": len(moved), "skipped_count": len(skipped), "moved": moved, "skipped": skipped},
            summary=f"Moved {len(moved)} file(s) ({len(skipped)} skipped).",
            artifacts=[{"name": manifest_path.name, "kind": "manifest", "path": str(manifest_path)}],
        )

    def verify(self, params: dict[str, Any], result: CapabilityResult, ctx: ExecutionContext) -> VerificationCheck:
        moved = result.output.get("moved", [])
        verified_items = 0
        mismatches: list[str] = []
        for item in moved:
            dest = Path(item["destination"])
            if dest.exists() and _sha256_file(dest) == item.get("sha256"):
                verified_items += 1
            else:
                mismatches.append(str(dest))
        passed = len(mismatches) == 0
        return VerificationCheck(
            verifier="filesystem.move_and_sha256",
            passed=passed,
            evidence={"verified_count": verified_items, "total_moved": len(moved), "mismatches": mismatches},
        )


class FindDuplicatesCapability(Capability):
    spec = CapabilitySpec(
        id="files.find_duplicates",
        name="Find Duplicate Files",
        description="Compute SHA-256 content hashes to safely identify duplicate files without deleting anything.",
        risk_level=RiskLevel.L0,
        category="files",
        input_schema={
            "type": "object",
            "properties": {
                "directory": {"type": "string"},
                "recursive": {"type": "boolean", "default": True},
            },
            "required": ["directory"],
        },
    )

    def preview(self, params: dict[str, Any], ctx: ExecutionContext) -> dict[str, Any]:
        target = resolve_confined_path(params["directory"], ctx.approved_roots)
        return {"action": "hash_scan_read_only", "directory": str(target)}

    def execute(self, params: dict[str, Any], ctx: ExecutionContext) -> CapabilityResult:
        target = resolve_confined_path(params["directory"], ctx.approved_roots)
        if not target.exists() or not target.is_dir():
            raise FileNotFoundError(f"Directory not found: {target}")

        files = _iter_files(target, recursive=bool(params.get("recursive", True)))
        by_hash: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for f in files:
            digest = _sha256_file(f)
            by_hash[digest].append({"name": f.name, "path": str(f), "size": f.stat().st_size})

        groups = [
            {"sha256": digest, "count": len(entries), "files": entries}
            for digest, entries in by_hash.items()
            if len(entries) > 1
        ]
        reclaimable = sum((g["count"] - 1) * g["files"][0]["size"] for g in groups)

        report_path = ctx.artifacts_dir / f"duplicates_report_{ctx.task_id}.json"
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps({"groups": groups, "reclaimable_bytes": reclaimable}, indent=2), encoding="utf-8")

        return CapabilityResult(
            output={
                "directory": str(target),
                "scanned_files": len(files),
                "duplicate_groups": groups,
                "duplicate_group_count": len(groups),
                "reclaimable_bytes": reclaimable,
            },
            summary=f"Scanned {len(files)} file(s); found {len(groups)} duplicate group(s) ({reclaimable} bytes reclaimable).",
            artifacts=[{"name": report_path.name, "kind": "report", "path": str(report_path)}],
        )

    def verify(self, params: dict[str, Any], result: CapabilityResult, ctx: ExecutionContext) -> VerificationCheck:
        groups = result.output.get("duplicate_groups", [])
        valid = all(
            len(g["files"]) > 1 and all(Path(f["path"]).exists() for f in g["files"])
            for g in groups
        )
        return VerificationCheck(
            verifier="filesystem.duplicate_hashes_exist",
            passed=valid,
            evidence={"duplicate_group_count": len(groups), "reclaimable_bytes": result.output.get("reclaimable_bytes", 0)},
        )


class BulkRenameCapability(Capability):
    spec = CapabilitySpec(
        id="files.bulk_rename",
        name="Bulk Rename Files",
        description="Rename files in an approved directory using a clean prefix and sequence numbering.",
        risk_level=RiskLevel.L2,
        category="files",
        input_schema={
            "type": "object",
            "properties": {
                "directory": {"type": "string"},
                "prefix": {"type": "string", "default": "doc"},
                "extensions": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["directory"],
        },
    )

    def preview(self, params: dict[str, Any], ctx: ExecutionContext) -> dict[str, Any]:
        target = resolve_confined_path(params["directory"], ctx.approved_roots)
        prefix = sanitize_filename(str(params.get("prefix") or "doc"))
        files = _iter_files(target, extensions=params.get("extensions"), recursive=False)
        sample = [
            {"from": f.name, "to": f"{prefix}_{idx:03d}_{sanitize_filename(re.sub(r'[^A-Za-z0-9]+', '_', f.stem)).lower()}{f.suffix.lower()}"}
            for idx, f in enumerate(files[:15], start=1)
        ]
        return {"action": "bulk_rename", "directory": str(target), "prefix": prefix, "file_count": len(files), "sample": sample}

    def execute(self, params: dict[str, Any], ctx: ExecutionContext) -> CapabilityResult:
        target = resolve_confined_path(params["directory"], ctx.approved_roots)
        if not target.exists() or not target.is_dir():
            raise FileNotFoundError(f"Directory not found: {target}")

        prefix = sanitize_filename(str(params.get("prefix") or "doc"))
        files = _iter_files(target, extensions=params.get("extensions"), recursive=False)
        renamed: list[dict[str, str]] = []

        for idx, f in enumerate(files, start=1):
            slug = re.sub(r"[^A-Za-z0-9]+", "_", f.stem).strip("_").lower() or "file"
            desired_name = f"{prefix}_{idx:03d}_{slug}{f.suffix.lower()}"
            if f.name == desired_name:
                continue
            dest = _unique_destination(target / desired_name)
            digest = _sha256_file(f)
            f.rename(dest)
            renamed.append({"source": str(f), "destination": str(dest), "sha256": digest})

        return CapabilityResult(
            output={"directory": str(target), "renamed_count": len(renamed), "renamed": renamed},
            summary=f"Renamed {len(renamed)} file(s) with prefix '{prefix}'.",
        )

    def verify(self, params: dict[str, Any], result: CapabilityResult, ctx: ExecutionContext) -> VerificationCheck:
        renamed = result.output.get("renamed", [])
        ok = all(Path(r["destination"]).exists() and _sha256_file(Path(r["destination"])) == r["sha256"] for r in renamed)
        return VerificationCheck(
            verifier="filesystem.rename_and_sha256",
            passed=ok,
            evidence={"renamed_count": len(renamed), "all_verified": ok},
        )
