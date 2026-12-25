# Known Limitations

1. **Windows Installer Packaging (NSIS/MSI)**: `rustc 1.101.0`, `cargo 1.101.0`, Visual Studio 2022 C++ Build Tools (`link.exe`), `Cargo.lock` (377 crates), backend supervisor (`src/backend.rs`), and PNG/ICO icons are all installed and verified. `cargo build --release` produces the standalone Windows `nexus-desktop.exe`; producing `.msi`/`.exe` NSIS installer bundles requires installing `@tauri-apps/cli` and running `tauri build`.
2. **System Tray & Global Hotkey (Native Host)**: Keyboard command palette (`Ctrl+K`) works inside the desktop UI. OS-wide global hotkey registration and Windows system-tray minimization inside `src-tauri/src/lib.rs` are planned follow-ups.
3. **`uv` Not Installed**: Using Python 3.14.3 `.venv` inside `services/api`. `services/api/pyproject.toml` is kept `uv`-compatible.
4. **Optional OCR Binary**: Scanned PDFs are accurately detected and flagged (`needs_ocr: true`, confidence `0.25`). An optional `pytesseract` + `Pillow` OCR hook is wired in `documents/processor.py` and activates automatically when the `tesseract` binary and Python packages are installed.
5. **DRM / Protected UWP Windows**: Native desktop apps that enforce `SetWindowDisplayAffinity(WDA_MONITOR)` (such as protected courseware viewers) block screen capture by OS design. ProxyBench refuses to bypass OS security boundaries or CAPTCHA/MFA prompts.
6. **Future Distributed Scale**: Execution is local-first on SQLite WAL with APScheduler. Temporal, PostgreSQL, and remote multi-machine workers remain future extension points.
