---
name: release-packaging
description: Package the Tauri desktop app and local FastAPI service for Windows, macOS, and Linux.
---

# Release Packaging Skill

1. Read `AGENTS.md`, `memory-bank/techContext.md`, and current release notes.
2. Build a standalone FastAPI executable with PyInstaller for each target OS and architecture.
3. Bundle each executable as a Tauri sidecar using the exact target-triple filename required by Tauri 2.
4. Implement sidecar startup, readiness polling, error reporting, and graceful shutdown before shipping.
5. Bind FastAPI to `127.0.0.1` on a dynamically selected or reserved local port. Avoid fixed-port collisions where practical.
6. Restrict Tauri shell permissions to the exact sidecar command and arguments.
7. Test clean installs on Windows, macOS, and Linux. Do not assume a build on one OS creates valid artifacts for another.
8. Verify audio decoder availability. Document or bundle FFmpeg only after reviewing redistribution licenses. Ship third-party notices with each installer (see `THIRD_PARTY_LICENSES.md`), and re-check it when dependencies or targets change.
9. Keep user data in OS-native application data directories and preserve it across app upgrades.
10. Produce checksums and document signing/notarization requirements for public releases.
