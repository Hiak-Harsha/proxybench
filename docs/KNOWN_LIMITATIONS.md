# Known Limitations

1. **Unsigned Windows Installers**: `NEXUS_0.1.0_x64_en-US.msi` (2.96 MiB) and `NEXUS_0.1.0_x64-setup.exe` (1.94 MiB) build cleanly via Tauri 2 (`tauri build`). Code signing requires a commercial Windows Authenticode certificate (SmartScreen may warn on unsigned local installers).
2. **`uv` Not Installed**: Using Python 3.14.3 `.venv` inside `services/api`. `services/api/pyproject.toml` is kept `uv`-compatible.
3. **Optional OCR Binary**: Scanned PDFs are accurately detected and flagged (`needs_ocr: true`, confidence `0.25`). An optional `pytesseract` + `Pillow` OCR hook is wired in `documents/processor.py` and activates automatically when the `tesseract` binary and Python packages are installed.
4. **DRM / Protected UWP Windows**: Native desktop apps that enforce `SetWindowDisplayAffinity(WDA_MONITOR)` (such as protected courseware viewers) block screen capture by OS design. ProxyBench refuses to bypass OS security boundaries or CAPTCHA/MFA prompts.
5. **Future Distributed Scale**: Execution is local-first on SQLite WAL with APScheduler. Temporal, PostgreSQL, and remote multi-machine workers remain future extension points.
