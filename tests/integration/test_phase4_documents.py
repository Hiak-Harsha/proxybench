from pathlib import Path

import pymupdf
from fastapi.testclient import TestClient
from nexus_api.core.config import Settings
from nexus_api.core.enums import TaskStatus
from nexus_api.main import create_app
from openpyxl import load_workbook


def _make_pdf_with_table(path: Path) -> None:
    doc = pymupdf.open()
    doc.set_metadata({"title": "Q4 Budget Summary", "author": "NEXUS QA"})
    page = doc.new_page()
    page.insert_text((50, 50), "Quarterly Budget Report 2026\nAll figures in USD.", fontsize=12)

    # Draw a crisp 3x3 table with explicit borders so find_tables() detects it reliably
    x_cols = [50, 200, 350, 500]
    y_rows = [100, 130, 160, 190]
    for y in y_rows:
        page.draw_line((x_cols[0], y), (x_cols[-1], y))
    for x in x_cols:
        page.draw_line((x, y_rows[0]), (x, y_rows[-1]))

    data = [
        ["Department", "Budget", "Actual"],
        ["Engineering", "120000", "115000"],
        ["Research", "80000", "79500"],
    ]
    for r_idx, row in enumerate(data):
        for c_idx, val in enumerate(row):
            page.insert_text((x_cols[c_idx] + 8, y_rows[r_idx] + 20), val, fontsize=10)

    doc.save(str(path))
    doc.close()


def _make_client(tmp_path: Path) -> tuple[TestClient, Path]:
    docs_dir = tmp_path / "docs"
    docs_dir.mkdir()
    cfg = Settings(
        data_dir=tmp_path / "data",
        artifacts_dir=tmp_path / "artifacts",
        NEXUS_APPROVED_ROOTS=str(docs_dir),
    )
    return TestClient(create_app(cfg)), docs_dir


def test_extract_pdf_summary_and_handles_corrupt_pdf(tmp_path: Path) -> None:
    client, docs_dir = _make_client(tmp_path)
    _make_pdf_with_table(docs_dir / "budget.pdf")
    (docs_dir / "broken.pdf").write_bytes(b"definitely-not-a-pdf")

    resp = client.post(
        "/api/v1/tasks",
        json={"instruction": "Extract and summarize all PDFs", "root_path": str(docs_dir)},
    )
    assert resp.status_code == 200
    task = resp.json()
    assert task["status"] == TaskStatus.COMPLETED.value
    assert all(v["passed"] for v in task["verifications"])

    summary_out = task["steps"][1]["output"]
    assert summary_out["pdf_count"] == 2
    assert summary_out["ok_count"] == 1
    assert summary_out["error_count"] == 1

    # Artifact download endpoint works
    assert len(task["artifacts"]) == 2
    dl = client.get(f"/api/v1/artifacts/{task['artifacts'][0]['id']}/download")
    assert dl.status_code == 200
    assert "Quarterly Budget Report" in dl.text


def test_extract_pdf_tables_to_csv_and_xlsx(tmp_path: Path) -> None:
    client, docs_dir = _make_client(tmp_path)
    _make_pdf_with_table(docs_dir / "budget.pdf")

    resp = client.post(
        "/api/v1/tasks",
        json={"instruction": "Extract tables from all PDFs to CSV and Excel", "root_path": str(docs_dir)},
    )
    assert resp.status_code == 200
    task = resp.json()
    assert task["status"] == TaskStatus.COMPLETED.value
    assert all(v["passed"] for v in task["verifications"])

    out = task["steps"][1]["output"]
    assert out["table_count"] >= 1
    assert out["row_count"] >= 2

    csv_path = Path(out["csv_path"])
    xlsx_path = Path(out["xlsx_path"])
    assert "Engineering" in csv_path.read_text(encoding="utf-8")

    wb = load_workbook(str(xlsx_path))
    assert len(wb.sheetnames) >= 1
    ws = wb[wb.sheetnames[0]]
    values = [list(r) for r in ws.iter_rows(values_only=True)]
    flat = " ".join(str(v) for row in values for v in row if v is not None)
    assert "Engineering" in flat
    assert "115000" in flat


def test_scanned_pdf_ocr_extracts_text_when_tesseract_available(tmp_path: Path) -> None:
    import pytest
    from nexus_api.documents.processor import _ocr_available, extract_pdf

    if not _ocr_available():
        pytest.skip("Tesseract OCR not installed in this environment")

    # Render text onto a raster image and embed it in an image-only PDF (no text layer)
    src = pymupdf.open()
    src_page = src.new_page(width=500, height=200)
    src_page.insert_text((36, 100), "PROXYBENCH OCR VERIFICATION 2026", fontsize=18)
    png_bytes = src_page.get_pixmap(dpi=200).tobytes("png")
    src.close()

    scanned_pdf = tmp_path / "scanned.pdf"
    dst = pymupdf.open()
    dst_page = dst.new_page(width=500, height=200)
    dst_page.insert_image(dst_page.rect, stream=png_bytes)
    dst.save(str(scanned_pdf))
    dst.close()

    extraction = extract_pdf(scanned_pdf, extract_tables=False)
    assert extraction.ocr_engine_available is True
    assert extraction.status == "ok"
    assert extraction.needs_ocr is False
    assert extraction.pages[0]["used_ocr"] is True
    assert "PROXYBENCH" in extraction.full_text_excerpt.upper()
    assert "2026" in extraction.full_text_excerpt
