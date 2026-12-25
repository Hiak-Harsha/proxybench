---
name: release-engineering
description: Packaging, installation, backup, and upgrade checklist for NEXUS Windows releases.
---

# Release Engineering Checklist

- [ ] Clean build succeeds for frontend (`npm run build`), backend tests (`pytest`), and Tauri installer (`cargo tauri build`).
- [ ] `scripts/doctor.ps1` verifies runtime prerequisites cleanly.
- [ ] Local SQLite database and artifacts initialize in OS app-data directory, not inside Program Files.
- [ ] Database migrations run cleanly on fresh and existing databases.
- [ ] Graceful shutdown and restart recovery preserve task state without duplicate side effects.
- [ ] `docs/KNOWN_LIMITATIONS.md` and `docs/PROGRESS.md` reflect exact verified status.
