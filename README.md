# ChordScope

ChordScope is a local-first desktop music analysis application. It imports complete songs, analyzes them with traditional digital signal processing (DSP), and displays an audio waveform with synchronized chord segments.

## Product scope
- Import MP3, WAV, FLAC, and M4A files.
- Persistent local audio library and analysis metadata.
- Waveform playback with synchronized chord timeline.
- Estimated chord labels, including common triads, seventh chords, suspended chords, extensions, and bass-informed slash-chord guesses.
- BPM and key estimates.
- Chord progression summary.
- Guitar/piano voicing views and TXT/CSV/PDF export are planned UI/product features; the starter implementation marks these as follow-up work rather than pretending they are complete.

## Architecture
- Tauri 2: desktop shell.
- React 19 + TypeScript + Vite + Tailwind CSS 4 + shadcn/ui: interface.
- FastAPI: local HTTP API.
- Librosa + NumPy + SciPy: offline audio analysis.
- SQLite: track metadata and analysis JSON.
- Local filesystem: original audio and exports.

The API binds to `127.0.0.1` only. No account, cloud service, remote inference API, or LLM is used.

## Requirements
- Python 3.11+
- Node.js 20+
- Rust stable and the Tauri 2 platform prerequisites
- FFmpeg available on PATH for broad MP3/M4A/FLAC decoding support

## Development

### Quick start (macOS/Linux)

The repository root has a `Makefile` that runs both dev servers together:

```bash
make install   # create the backend venv and install backend/frontend dependencies
make dev       # backend on http://127.0.0.1:8765 + Vite UI on http://localhost:5173
```

Use `make dev-backend` or `make dev-frontend` to run only one side. The manual steps below are equivalent.

### 1. Start the API

```bash
cd backend
python -m venv .venv
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -e '.[dev]'
uvicorn app.main:app --host 127.0.0.1 --port 8765 --reload
```

### 2. Start the web UI

```bash
cd frontend
npm install
npm run dev
```

Open the Vite URL. The UI expects the API at `http://127.0.0.1:8765`.

### 3. Start the Tauri shell

The current Tauri shell is a frontend wrapper. During development, start the API first, then run:

```bash
cd frontend
npm run tauri dev
```

## Local data
By default, data is stored in:
- Windows: `%LOCALAPPDATA%/ChordScope/`
- macOS: `~/Library/Application Support/ChordScope/`
- Linux: `$XDG_DATA_HOME/chordscope/` or `~/.local/share/chordscope/`

Set `CHORDSCOPE_DATA_DIR` to override this location. Audio files are stored under `audio/`; SQLite is stored in `chordscope.sqlite3`.

## Current limitations
- Chord recognition is a transparent DSP baseline, not a studio-grade transcription system. Full mixes contain overlapping instruments, non-chord tones, tuning variation, and ambiguous voicings. Extensions and inversions are estimates and should be shown with confidence.
- The first analyzer uses chroma-template matching and bass-register evidence. It does not perform source separation or instrument transcription.
- The initial UI includes waveform playback, chord timeline, BPM/key, library, and JSON-backed analysis details. Guitar/piano fingering diagrams and TXT/CSV/PDF export need implementation before calling the MVP feature-complete.
- Tauri currently wraps the frontend. Production packaging still needs a per-platform FastAPI sidecar build and startup/health-check lifecycle. See `.agents/skills/release-packaging/SKILL.md`.

## Checks

```bash
cd backend && pytest
cd frontend && npm run typecheck && npm run build
```

## License
Choose a license before public distribution. Check the licenses of bundled audio codecs and dependencies before packaging.
