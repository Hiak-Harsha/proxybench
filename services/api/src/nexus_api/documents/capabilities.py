from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from nexus_api.capabilities.base import (
    Capability,
    CapabilityResult,
    CapabilitySpec,
    ExecutionContext,
    VerificationCheck,
)
from nexus_api.core.enums import RiskLevel
from nexus_api.documents.processor import (
    ExtractedTable,
    export_tables_to_csv,
    export_tables_to_xlsx,
    extract_pdf,
)
from nexus_api.security.paths import resolve_confined_path


class ExtractDocumentSummaryCapability(Capability):
    spec = CapabilitySpec(
        id="docs.extract_summary",
        name="Extract PDF Text & Summary",
        description="Parse PDFs in an approved directory with PyMuPDF, extracting text, metadata, page counts, OCR flags, and confidence.",
        risk_level=RiskLevel.L0,
        category="documents",
        input_schema={
            "type": "object",
            "properties": {
                "directory": {"type": "string"},
                "recursive": {"type": "boolean", "default": False},
            },
            "required": ["directory"],
        },
    )

    def preview(self, params: dict[str, Any], ctx: ExecutionContext) -> dict[str, Any]:
        target = resolve_confined_path(params["directory"], ctx.approved_roots)
        return {"action": "extract_pdf_summary_read_only", "directory": str(target)}

    def execute(self, params: dict[str, Any], ctx: ExecutionContext) -> CapabilityResult:
        target = resolve_confined_path(params["directory"], ctx.approved_roots)
        if not target.exists() or not target.is_dir():
            raise FileNotFoundError(f"Directory not found: {target}")

        recursive = bool(params.get("recursive", False))
        iterator = target.rglob("*.pdf") if recursive else target.glob("*.pdf")
        pdfs = sorted(p for p in iterator if p.is_file())

        documents: list[dict[str, Any]] = []
        ok_count = 0
        needs_ocr_count = 0
        error_count = 0

        for pdf in pdfs:
            ext = extract_pdf(pdf, extract_tables=False)
            if ext.status == "ok":
                ok_count += 1
            elif ext.status == "needs_ocr":
                needs_ocr_count += 1
            else:
                error_count += 1
            documents.append(
                {
                    "name": ext.name,
                    "path": ext.path,
                    "status": ext.status,
                    "page_count": ext.page_count,
                    "char_count": ext.char_count,
                    "confidence": ext.confidence,
                    "needs_ocr": ext.needs_ocr,
                    "metadata": ext.metadata,
                    "excerpt": ext.full_text_excerpt,
                    "pages": ext.pages,
                    "error": ext.error,
                }
            )

        ctx.artifacts_dir.mkdir(parents=True, exist_ok=True)
        json_path = ctx.artifacts_dir / f"document_summary_{ctx.task_id}.json"
        md_path = ctx.artifacts_dir / f"document_summary_{ctx.task_id}.md"

        payload = {
            "directory": str(target),
            "pdf_count": len(pdfs),
            "ok_count": ok_count,
            "needs_ocr_count": needs_ocr_count,
            "error_count": error_count,
            "documents": documents,
        }
        json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

        md_lines = [
            "# Document Summary Report",
            "",
            f"- **Directory:** `{target}`",
            f"- **PDFs scanned:** {len(pdfs)} (OK: {ok_count}, Needs OCR: {needs_ocr_count}, Errors: {error_count})",
            "",
        ]
        for doc in documents:
            md_lines.append(f"## {doc['name']} (`{doc['status']}`)")
            md_lines.append(
                f"- Pages: {doc['page_count']} | Characters: {doc['char_count']} | Confidence: {doc['confidence']}"
            )
            if doc["metadata"]:
                md_lines.append(f"- Metadata: `{json.dumps(doc['metadata'])}`")
            if doc["error"]:
                md_lines.append(f"- Error: {doc['error']}")
            elif doc["excerpt"]:
                md_lines.append("")
                md_lines.append(f"> {doc['excerpt'][:400].replace(chr(10), ' ')}")
            md_lines.append("")
        md_path.write_text("\n".join(md_lines), encoding="utf-8")

        return CapabilityResult(
            output={**payload, "report_json": str(json_path), "report_markdown": str(md_path)},
            summary=(
                f"Extracted {len(pdfs)} PDF(s): {ok_count} OK, "
                f"{needs_ocr_count} needing OCR, {error_count} error(s)."
            ),
            artifacts=[
                {"name": json_path.name, "kind": "summary_json", "path": str(json_path)},
                {"name": md_path.name, "kind": "summary_markdown", "path": str(md_path)},
            ],
        )

    def verify(self, params: dict[str, Any], result: CapabilityResult, ctx: ExecutionContext) -> VerificationCheck:
        json_exists = Path(str(result.output.get("report_json", ""))).exists()
        md_exists = Path(str(result.output.get("report_markdown", ""))).exists()
        return VerificationCheck(
            verifier="documents.summary_artifacts_exist",
            passed=json_exists and md_exists,
            evidence={
                "pdf_count": result.output.get("pdf_count", 0),
                "json_report_exists": json_exists,
                "markdown_report_exists": md_exists,
            },
        )


class ExtractTablesCapability(Capability):
    spec = CapabilitySpec(
        id="docs.extract_tables",
        name="Extract PDF Tables to CSV & Excel",
        description="Detect structured tables inside PDFs with PyMuPDF and export verified CSV and Excel (.xlsx) artifacts.",
        risk_level=RiskLevel.L0,
        category="documents",
        input_schema={
            "type": "object",
            "properties": {
                "directory": {"type": "string"},
                "recursive": {"type": "boolean", "default": False},
            },
            "required": ["directory"],
        },
    )

    def preview(self, params: dict[str, Any], ctx: ExecutionContext) -> dict[str, Any]:
        target = resolve_confined_path(params["directory"], ctx.approved_roots)
        return {"action": "extract_tables_to_csv_and_xlsx", "directory": str(target)}

    def execute(self, params: dict[str, Any], ctx: ExecutionContext) -> CapabilityResult:
        target = resolve_confined_path(params["directory"], ctx.approved_roots)
        if not target.exists() or not target.is_dir():
            raise FileNotFoundError(f"Directory not found: {target}")

        recursive = bool(params.get("recursive", False))
        iterator = target.rglob("*.pdf") if recursive else target.glob("*.pdf")
        pdfs = sorted(p for p in iterator if p.is_file())

        all_tables: list[ExtractedTable] = []
        failed_files: list[dict[str, str]] = []
        for pdf in pdfs:
            ext = extract_pdf(pdf, extract_tables=True)
            if ext.error:
                failed_files.append({"name": ext.name, "status": ext.status, "error": ext.error})
            else:
                all_tables.extend(ext.tables)

        csv_path = export_tables_to_csv(all_tables, ctx.artifacts_dir / f"tables_{ctx.task_id}.csv")
        xlsx_path = export_tables_to_xlsx(all_tables, ctx.artifacts_dir / f"tables_{ctx.task_id}.xlsx")

        total_rows = sum(len(t.rows) for t in all_tables)
        return CapabilityResult(
            output={
                "directory": str(target),
                "pdf_count": len(pdfs),
                "table_count": len(all_tables),
                "row_count": total_rows,
                "failed_files": failed_files,
                "csv_path": str(csv_path),
                "xlsx_path": str(xlsx_path),
                "tables_preview": [
                    {
                        "source_file": t.source_file,
                        "page_number": t.page_number,
                        "headers": t.headers,
                        "row_count": len(t.rows),
                        "sample_rows": t.rows[:5],
                    }
                    for t in all_tables[:10]
                ],
            },
            summary=f"Extracted {len(all_tables)} table(s) ({total_rows} rows) from {len(pdfs)} PDF(s) to CSV and Excel.",
            artifacts=[
                {"name": csv_path.name, "kind": "csv", "path": str(csv_path)},
                {"name": xlsx_path.name, "kind": "xlsx", "path": str(xlsx_path)},
            ],
        )

    def verify(self, params: dict[str, Any], result: CapabilityResult, ctx: ExecutionContext) -> VerificationCheck:
        csv_file = Path(str(result.output.get("csv_path", "")))
        xlsx_file = Path(str(result.output.get("xlsx_path", "")))
        csv_ok = csv_file.exists() and csv_file.stat().st_size > 0
        xlsx_ok = xlsx_file.exists() and xlsx_file.stat().st_size > 0
        return VerificationCheck(
            verifier="documents.csv_and_xlsx_verified",
            passed=csv_ok and xlsx_ok,
            evidence={
                "csv_bytes": csv_file.stat().st_size if csv_file.exists() else 0,
                "xlsx_bytes": xlsx_file.stat().st_size if xlsx_file.exists() else 0,
                "table_count": result.output.get("table_count", 0),
                "row_count": result.output.get("row_count", 0),
            },
        )
