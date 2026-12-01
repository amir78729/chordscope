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

## Layer separation
- Deterministic and model-free: librosa HPSS on mid/side channels, a 180 Hz bass low-pass, and a 120 Hz vocal high-pass.
- Analysis/decoding sample rate is 22050 Hz; layers are written as 16-bit PCM WAV.
- Stereo sources produce `vocals`, `drums`, `bass`, and `other`. Mono sources produce three layers (no `other`).
- Every layer set is scaled by one shared gain so the layers reconstruct the decoded mix without clipping.
- Costs roughly 0.08x realtime once warm (measured 30 s of stereo audio in ~2.3 s), plus WAV writing. Separation is capped at 10 minutes per track.
- Jobs are daemon threads plus an in-memory status map. This assumes the usual single-process local API; running multiple workers would need a shared job store.
- Cached results: `stems/<track-id>/{vocals,drums,bass,other}.wav` and `manifest.json`.

## Local development ports
- Vite: `127.0.0.1:5173`
- FastAPI: `127.0.0.1:8765`

## Audio decoding
Install FFmpeg and make it available on PATH for broad codec support. Decoder behavior can vary by OS and package build.

## Storage
Default data directory is platform-native and can be overridden with `CHORDSCOPE_DATA_DIR`. Never store user audio in the repository.

## Packaging
The Tauri shell must ship a platform-specific FastAPI sidecar. Build a separate executable for each OS/architecture and bundle it with the matching Tauri target triple. Sidecar process supervision and graceful shutdown are release requirements. No version-separation model is fetched at runtime.
