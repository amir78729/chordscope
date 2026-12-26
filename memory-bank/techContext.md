# Technical Context

## Stack
- Tauri 2
- React 19, TypeScript, Vite
- Tailwind CSS 4 via `@tailwindcss/vite` (default theme; utilities in JSX, minimal base CSS)
- shadcn/ui `radix-nova` preset with Radix primitives; UI primitives live in `frontend/src/components/ui`
- Geist font bundled locally via `@fontsource-variable/geist` (no runtime network fetch)
- FastAPI, Uvicorn, Python 3.11+
- Librosa, NumPy, SciPy, SoundFile
- SQLite via Python standard library
- WaveSurfer.js for waveform rendering
- Native Web Audio API for metronome clicks; no sample asset or new dependency.
  `npm test` uses Node's test runner and the installed TypeScript compiler to test
  beat-grid math and scheduling/cancellation with a fake audio context.

## Layer separation
- The UI uses bundled DSP layers for clean-install song preparation; imports enqueue
  automatically, and existing unprepared songs enqueue when opened. The optional
  HTDemucs prototype supports 30 minutes/500 MB imports, defaults playback to Layers, and streams
  30-second chunks with 1-second context through one loaded model. Float WAV
  intermediates permit full-song peak/RMS and one shared gain without holding the
  complete song/layers in memory. Publication still copies atomically. Free-space
  estimation includes intermediates/output/publication; inference timeouts scale
  with duration and the 6 GiB worker memory cap remains. Internal DSP stays at 10 min.
- Deterministic and model-free: librosa HPSS on mid/side channels, a 180 Hz bass low-pass, and a 120 Hz vocal high-pass.
- Analysis/decoding sample rate is 22050 Hz; layers are written as 16-bit PCM WAV.
- Stereo sources produce `vocals`, `drums`, `bass`, and `other`. Mono sources produce three layers (no `other`).
- Every layer set is scaled by one shared gain so the layers reconstruct the decoded mix without clipping.
- Costs roughly 0.08x realtime once warm (measured 30 s of stereo audio in ~2.3 s), plus WAV writing. Separation is capped at 10 minutes per track.
- Jobs are daemon threads plus an in-memory status map. This assumes the usual single-process local API; running multiple workers would need a shared job store.
- Cached results: `stems/<track-id>/{vocals,drums,bass,other}.wav` and `manifest.json`.
- Layer downloads reuse the existing stem media URL with `?download=1`. The API serves the stored WAV byte-for-byte with `Content-Disposition: attachment` and a sanitized `<song> - <layer>.wav` filename; no transcoding is involved.

## AI layers evidence
- `app/analysis/layer_evidence.py` (backend env: librosa/NumPy) scores HTDemucs
  outputs after the worker finishes; the worker env stays model-only. Bands (Hz):
  bass 30–300, vocals 150–5000, guitar 80–5000, piano 27–4200, drums/other broadband.
- Decodes each layer at 11.025 kHz mono sequentially to bound memory (~80 MB per
  30-minute layer at a time).

## Planned local model prototype (not installed)
- Design artifacts: `specs/001-local-model-separation/`. Approved scope is optional private pretrained separation only; musical analysis stays in the unchanged backend environment.
- Candidate: official Demucs 4.1.0 / single HTDemucs safetensors, explicit checksum-pinned installation and direct local loading; no inference-time model download. Code is MIT; upstream explicitly leaves weight licensing unclear, so distribution is not cleared.
- Proposed worker: separate native Python 3.11 CPU environment, Torch 2.8.0, NumPy 2.2.6, 44.1 kHz stereo output, 7.8 s segments/25% overlap/shifts=0, one active run. Full lock/import/runtime/quality checks remain pending.
- API will supervise a JSONL subprocess; immutable identified sets preserve legacy DSP files and completed candidate results. Private staging and evaluations remain outside public media mounts. No implementation has changed yet.

## Local development ports
- Vite: `127.0.0.1:9441`
- FastAPI: `127.0.0.1:9477`

## Audio decoding
Install FFmpeg and make it available on PATH for broad codec support. Decoder behavior can vary by OS and package build.

## Storage
Default data directory is platform-native and can be overridden with `CHORDSCOPE_DATA_DIR`. Never store user audio in the repository.

## Packaging
`make desktop` uses the repository backend venv; `make desktop-build` runs
`scripts/build_sidecar.py` (PyInstaller packaging extra), then Tauri with
`tauri.release.conf.json` to bundle the native target-triple API binary. Installed
apps load embedded UI assets, spawn the sibling API executable, and require no
system Python or frontend server. Build separately per OS/architecture.

`app.desktop` reserves an ephemeral IPv4 loopback socket and passes it to Uvicorn.
It emits JSON readiness after startup. Tauri owns stdin; EOF requests graceful
shutdown with bounded forced cleanup for blocked analysis and worker descendants.
Rust waits at most 60 seconds for startup and 10 seconds for teardown. No HTTP
shutdown endpoint or frontend shell execution permission is exposed. React gets
the runtime API URL through `backend_url`; CSP permits HTTP only on local loopback.
FFmpeg and optional model runtime/assets remain external. The standard
`model-runtime/htdemucs-py311` interpreter is found automatically for desktop
launches. The macOS arm64 release `.app` build and packaged API startup/application
quit smoke test passed on 2026-12-17. Cross-platform clean installs, window-close
interaction, active-worker teardown and signing remain release checks.
`.github/workflows/release.yml` builds native macOS and Windows installers on
`v*` tags, collects checksums, and creates one draft GitHub release after both
platform jobs complete. It can be dispatched for an existing tag. The
workflow then opens a release approval PR; merging that PR runs
`.github/workflows/promote-release.yml`, which publishes the matching draft only
after verifying that it is still a draft. Because GitHub suppresses follow-on
workflow events created by the default Actions token, the promotion workflow also
checks merged approval PRs every five minutes and supports manual dispatch. The
PyInstaller sidecar builder uses the platform-specific data-file separator
required by Windows. Without Apple credentials, the release collector removes
ad-hoc signatures and publishes only an unsigned macOS `.app.zip`; the generated
DMG is omitted because Gatekeeper reports it as damaged. FFmpeg and Apple
signing/notarization remain external.
