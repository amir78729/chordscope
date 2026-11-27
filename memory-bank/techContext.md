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

## Local development ports
- Vite: `127.0.0.1:5173`
- FastAPI: `127.0.0.1:8765`

## Audio decoding
Install FFmpeg and make it available on PATH for broad codec support. Decoder behavior can vary by OS and package build.

## Storage
Default data directory is platform-native and can be overridden with `CHORDSCOPE_DATA_DIR`. Never store user audio in the repository.

## Packaging
The Tauri shell must ship a platform-specific FastAPI sidecar. Build a separate executable for each OS/architecture and bundle it with the matching Tauri target triple. Sidecar process supervision and graceful shutdown are release requirements.
