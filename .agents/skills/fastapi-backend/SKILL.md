---
name: fastapi-backend
description: Build and maintain ChordScope's local FastAPI service, persistence, validation, and error handling.
---

# FastAPI Backend Skill

1. Read `AGENTS.md` and the relevant Memory Bank files.
2. Bind the service to loopback only. Do not expose it to the LAN by default.
3. Resolve storage through the central data-root helper; never scatter hard-coded paths.
4. Generate storage filenames. Never join an untrusted upload filename to a filesystem path.
5. Validate extensions, upload size, empty files, and decoder errors.
6. Keep SQLite access parameterized. Add migrations when schema changes become non-trivial.
7. Keep request/response schemas typed and stable.
8. Do not run unbounded CPU-heavy work in async request handlers. Use a job/status design for long analyses.
9. Add API tests for success, validation failures, persistence, and missing IDs.
10. Keep audio and analysis data local; do not add telemetry or remote APIs.
