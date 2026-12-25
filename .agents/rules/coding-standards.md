# Coding Standards

- **Python**: Use type hints on all public functions and methods. Use Pydantic v2 models for request/response/plan schemas. Use `structlog` (or structured JSON logging) with secret redaction. Never swallow exceptions silently; classify and propagate or record them explicitly.
- **TypeScript / React**: Strict mode enabled. No `any` unless documented and unavoidable. Keep feature modules isolated under `apps/desktop/src/features/`. All API calls go through `src/services/api.ts`.
- **Rust / Tauri**: Narrowly scoped Tauri commands and capabilities. Never expose unrestricted shell or filesystem plugins to the frontend webview.
- **Naming**: Consistent, descriptive names. Small, cohesive modules rather than monolith files.
- **No placeholders**: Never write mock data into production code paths or ship controls that do not invoke real backend actions.
