# Known Limitations

1. **Tauri Native Linker Prerequisite (`link.exe`)**: `rustc 1.101.0`, `cargo 1.101.0`, `apps/desktop/src-tauri/Cargo.lock` (377 crates locked & downloaded), backend lifecycle supervisor (`src/backend.rs`), security module (`src/security.rs`), and PNG/ICO icons are all complete. Compiling the native Windows `.exe`/installer requires **Visual Studio C++ Build Tools** (`Desktop development with C++`) because `cargo check` reports `linker 'link.exe' not found`.
2. **`uv` Not Installed**: Using Python 3.14.3 `.venv` inside `services/api`. `services/api/pyproject.toml` is kept `uv`-compatible.
3. **Optional OCR Binary**: Scanned PDFs are accurately detected and flagged (`needs_ocr: true`, confidence `0.25`). Installing `tesseract` enables future OCR text extraction on image-only PDFs.
4. **Deferred Capabilities**: Windows UI Automation (`pywinauto`), APScheduler recurring jobs, and cloud workers are documented architectural targets and not yet implemented.
