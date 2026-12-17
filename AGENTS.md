# AGENTS.md — ChordScope

## Mission
Build ChordScope, a local-first desktop application for analyzing complete music tracks. Users import audio, inspect a synchronized waveform and chord timeline, review tempo/key/progression, view guitar/piano voicings, and export analysis.

## Non-negotiable constraints
- The application is single-user and local-first. Do not add accounts, cloud storage, telemetry, remote APIs, or an LLM unless the product owner explicitly approves it.
- Original audio, SQLite data, and exports stay on the user's computer.
- Support Windows, macOS, and Linux.
- Desktop shell: Tauri 2. Frontend: React + TypeScript. Backend: Python + FastAPI.
- Audio analysis uses deterministic signal processing. Do not silently replace DSP with a hosted or pretrained inference service.
- Treat chord labels as estimates. Preserve confidence and allow uncertain/unknown results. Never imply perfect transcription.
- Keep analysis code independent from HTTP and UI code.

## Repository map
- `backend/app/`: FastAPI, persistence, audio/DSP pipeline.
- `frontend/src/`: React UI and API client.
- `src-tauri/`: Tauri desktop shell and packaging configuration.
- `memory-bank/`: durable project context. Update it when architecture, scope, or implementation state changes.
- `.agents/skills/`: focused instructions for specialized tasks.

## Engineering rules
- Python: type hints, small functions, pathlib, explicit errors, Ruff formatting/linting, pytest.
- TypeScript: strict mode, typed API models, small components, no `any` unless justified.
- Keep file paths inside the configured application data directory. Never trust uploaded filenames as paths.
- Validate file extensions and impose a configurable upload limit. Do not execute or interpret uploaded content.
- Keep CPU-heavy analysis out of request handlers when it becomes long-running; use a job model before adding concurrency.
- Avoid adding dependencies without a clear need. Pin compatible ranges in project manifests.
- Add tests for chord templates, segmentation, persistence, upload validation, and API behavior.
- Do not commit user audio, generated databases, build output, secrets, or machine-specific paths.

## Definition of done
- Relevant tests pass.
- Lint/type checks pass or any known failure is documented.
- User-visible behavior and limitations are documented.
- Memory Bank files reflect meaningful architectural or workflow changes.
- No network service is required for normal analysis or playback.

## Working protocol for coding agents
1. Read this file and the relevant Memory Bank files before editing.
2. Read the skill file for the subsystem being changed.
3. Inspect existing code before proposing a rewrite.
4. State a short plan for multi-file changes.
5. Make the smallest coherent change.
6. Run focused tests and report exact commands/results.
7. Update docs and Memory Bank when behavior or architecture changes.
8. Do not claim a build or test passed unless it was actually run.
9. Shut down development servers and free the ports you started once you no longer need them. Confirm with `lsof -nP -iTCP:<port> -sTCP:LISTEN` that the UI and API ports are free, and mention what you stopped. Leave a server running only when the user asked for it to stay up.
