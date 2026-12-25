from __future__ import annotations

import csv
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class ExtractedTable:
    source_file: str
    page_number: int
    table_index: int
    headers: list[str]
    rows: list[list[str]]


@dataclass
class DocumentExtraction:
    path: str
    name: str
    status: str  # "ok" | "needs_ocr" | "encrypted" | "corrupted"
    page_count: int = 0
    metadata: dict[str, str] = field(default_factory=dict)
    pages: list[dict[str, Any]] = field(default_factory=list)
    tables: list[ExtractedTable] = field(default_factory=list)
    full_text_excerpt: str = ""
    char_count: int = 0
    confidence: float = 0.0
    needs_ocr: bool = False
    ocr_engine_available: bool = False
    error: str | None = None


def _resolve_tesseract_cmd() -> str | None:
    found = shutil.which("tesseract")
    if found:
        return found
    default_win = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
    return str(default_win) if default_win.exists() else None


def _ocr_available() -> bool:
    if _resolve_tesseract_cmd() is None:
        return False
    try:
        import importlib.util

        return importlib.util.find_spec("pytesseract") is not None and importlib.util.find_spec("PIL") is not None
    except Exception:
        return False


def _run_ocr_on_page(page: Any) -> str:
    """Optional Tesseract OCR fallback for scanned PDF pages. Returns empty string if unavailable."""
    try:
        import io

        import pytesseract
        from PIL import Image

        cmd = _resolve_tesseract_cmd()
        if cmd:
            pytesseract.pytesseract.tesseract_cmd = cmd
        pix = page.get_pixmap(dpi=200)
        img = Image.open(io.BytesIO(pix.tobytes("png")))
        return (pytesseract.image_to_string(img) or "").strip()
    except Exception:
        return ""


def extract_pdf(path: Path, *, extract_tables: bool = True, max_excerpt_chars: int = 2000) -> DocumentExtraction:
    """Extract text, metadata, tables, and confidence indicators from a PDF via PyMuPDF."""
    if not path.exists():
        return DocumentExtraction(
            path=str(path),
            name=path.name,
            status="corrupted",
            error=f"File does not exist: {path}",
        )

    try:
        import pymupdf
    except ImportError as exc:
        raise RuntimeError("PyMuPDF is not installed. Run scripts/setup.ps1.") from exc

    ocr_ready = _ocr_available()

    try:
        doc = pymupdf.open(str(path))
    except Exception as exc:
        return DocumentExtraction(
            path=str(path),
            name=path.name,
            status="corrupted",
            ocr_engine_available=ocr_ready,
            error=f"Could not open PDF: {exc}",
        )

    try:
        if doc.is_encrypted:
            return DocumentExtraction(
                path=str(path),
                name=path.name,
                status="encrypted",
                page_count=len(doc),
                ocr_engine_available=ocr_ready,
                error="PDF is password-protected; refusing to guess credentials.",
            )

        raw_meta = doc.metadata or {}
        metadata = {
            k: str(v).strip()
            for k, v in raw_meta.items()
            if k in {"title", "author", "subject", "keywords", "creator", "producer", "creationDate"} and v
        }

        pages_data: list[dict[str, Any]] = []
        tables: list[ExtractedTable] = []
        all_text_parts: list[str] = []
        total_chars = 0

        for page_idx in range(len(doc)):
            page = doc[page_idx]
            text = (page.get_text("text") or "").strip()
            used_ocr = False
            if len(text) < 25 and ocr_ready:
                ocr_text = _run_ocr_on_page(page)
                if ocr_text:
                    text = ocr_text
                    used_ocr = True
            char_len = len(text)
            total_chars += char_len
            if text:
                all_text_parts.append(text)

            page_table_count = 0
            if extract_tables and hasattr(page, "find_tables"):
                try:
                    found = page.find_tables()
                    for t_idx, tbl in enumerate(getattr(found, "tables", [])):
                        extracted = tbl.extract()
                        if not extracted or len(extracted) < 1:
                            continue
                        cleaned_rows = [
                            [str(cell or "").strip() for cell in row]
                            for row in extracted
                        ]
                        headers = cleaned_rows[0]
                        body = cleaned_rows[1:] if len(cleaned_rows) > 1 else []
                        if any(h for h in headers) or any(any(c for c in r) for r in body):
                            tables.append(
                                ExtractedTable(
                                    source_file=path.name,
                                    page_number=page_idx + 1,
                                    table_index=t_idx,
                                    headers=headers,
                                    rows=body,
                                )
                            )
                            page_table_count += 1
                except Exception:
                    # Table detection can fail on complex vector drawings without invalidating text extraction
                    pass

            pages_data.append(
                {
                    "page_number": page_idx + 1,
                    "char_count": char_len,
                    "table_count": page_table_count,
                    "used_ocr": used_ocr,
                    "excerpt": text[:400],
                }
            )

        page_count = len(doc)
        avg_chars = (total_chars / page_count) if page_count else 0.0
        needs_ocr = page_count > 0 and avg_chars < 25.0
        status = "needs_ocr" if needs_ocr else "ok"
        confidence = 0.25 if needs_ocr else min(0.98, round(0.55 + (avg_chars / 500.0) * 0.43, 2))
        full_text = "\n\n".join(all_text_parts)

        return DocumentExtraction(
            path=str(path),
            name=path.name,
            status=status,
            page_count=page_count,
            metadata=metadata,
            pages=pages_data,
            tables=tables,
            full_text_excerpt=full_text[:max_excerpt_chars],
            char_count=total_chars,
            confidence=confidence,
            needs_ocr=needs_ocr,
            ocr_engine_available=ocr_ready,
        )
    finally:
        doc.close()


def export_tables_to_csv(tables: list[ExtractedTable], output_path: Path) -> Path:
    """Write extracted tables into a single normalized UTF-8 CSV file."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        if not tables:
            writer.writerow(["source_file", "page_number", "table_index", "message"])
            writer.writerow(["", "", "", "No structured tables detected."])
            return output_path

        max_cols = max(
            max([len(t.headers), *(len(r) for r in t.rows)])
            for t in tables
        )
        first = tables[0]
        header = ["source_file", "page_number", "table_index"] + [
            (first.headers[i] if i < len(first.headers) and first.headers[i] else f"col_{i + 1}")
            for i in range(max_cols)
        ]
        writer.writerow(header)
        for tbl in tables:
            for row in tbl.rows:
                padded = row + [""] * (max_cols - len(row))
                writer.writerow([tbl.source_file, tbl.page_number, tbl.table_index, *padded])
    return output_path


def export_tables_to_xlsx(tables: list[ExtractedTable], output_path: Path) -> Path:
    """Write extracted tables into a formatted Excel (.xlsx) workbook."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    output_path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    default_ws = wb.active
    assert default_ws is not None

    header_font = Font(bold=True, color="1A1A18")
    header_fill = PatternFill(start_color="E8EEF5", end_color="E8EEF5", fill_type="solid")

    if not tables:
        default_ws.title = "Summary"
        default_ws.append(["Status", "Details"])
        default_ws.append(["No Tables Found", "No structured tables were detected in the scanned PDFs."])
        wb.save(str(output_path))
        return output_path

    # Remove default sheet and create one sheet per table (capped cleanly at 31 chars)
    wb.remove(default_ws)
    for idx, tbl in enumerate(tables, start=1):
        safe_stem = Path(tbl.source_file).stem[:14].replace(":", "_").replace("/", "_").replace("\\", "_")
        sheet_name = f"T{idx}_P{tbl.page_number}_{safe_stem}"[:31]
        ws = wb.create_sheet(title=sheet_name)

        if tbl.headers:
            ws.append(tbl.headers)
            for cell in ws[1]:
                cell.font = header_font
                cell.fill = header_fill

        for row in tbl.rows:
            ws.append(row)

        for col in ws.columns:
            max_len = max((len(str(c.value or "")) for c in col), default=8)
            col_letter = col[0].column_letter
            ws.column_dimensions[col_letter].width = min(48, max(10, max_len + 3))

    wb.save(str(output_path))
    return output_path
