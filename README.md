# ChordScope

ChordScope is a local-first desktop music analysis application. It imports complete songs, analyzes them with traditional digital signal processing (DSP), and displays an audio waveform with synchronized chord segments.

## Product scope
- Import MP3, WAV, FLAC, and M4A files.
- Persistent local audio library and analysis metadata.
- Waveform playback with synchronized chord timeline.
- Estimated chord labels, including common triads, seventh chords, suspended chords, extensions, and bass-informed slash-chord guesses.
- BPM and key estimates.
- Chord progression summary.
- On-demand, local layer separation: estimated vocals, drums, bass, and other layers with an original/layered playback switch and per-layer mute.
- Guitar/piano voicing views and TXT/CSV/PDF export are planned UI/product features; the starter implementation marks these as follow-up work rather than pretending they are complete.

## Architecture
- Tauri 2: desktop shell.
- React 19 + TypeScript + Vite + Tailwind CSS 4 + shadcn/ui: interface.
- FastAPI: local HTTP API.
- Librosa + NumPy + SciPy: offline audio analysis and deterministic layer separation.
- SQLite: track metadata and analysis JSON.
- Local filesystem: original audio, cached stem WAVs, and exports.

The API binds to `127.0.0.1` only. No account, cloud service, remote inference API, or LLM is used.

### Layer separation

`POST /tracks/{id}/stems` starts a background job and `GET /tracks/{id}/stems` reports progress or the cached result. Separation uses harmonic/percussive separation plus mid/side center extraction at 22.05 kHz; no trained model or network call is involved. Stems are cached under `stems/<track-id>/` as 16-bit WAV files, so repeat visits do not re-run the job. Tracks longer than 10 minutes are rejected with a clear message. See "Current limitations" for quality expectations.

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

Each song has a URL at `/tracks/<song-id>`. Importing a song opens that URL; library links, browser Back/Forward, and refreshing the page restore the corresponding song from local storage. Unknown URLs and missing songs show a 404 page with a link back to the library. API connection failures show a retry action. Refresh restores the selected song, with playback paused at the start.

The frontend uses React Router with browser history. Vite supports direct song URLs in development and preview; any custom web host must serve `index.html` for frontend routes such as `/tracks/<song-id>`.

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

Set `CHORDSCOPE_DATA_DIR` to override this location. Audio files are stored under `audio/`, cached stems under `stems/<track-id>/`, and SQLite is stored in `chordscope.sqlite3`.

## Current limitations
- Chord recognition is a transparent DSP baseline, not a studio-grade transcription system. Full mixes contain overlapping instruments, non-chord tones, tuning variation, and ambiguous voicings. Extensions and inversions are estimates and should be shown with confidence.
- Layer separation is also a DSP estimate, not a pretrained stem model. It uses HPSS and mid/side center extraction: vocals and other centered instruments share the center layer, drum separation can smear cymbals, and the "other" layer carries wide/ambient content. Stems are cached at 22.05 kHz and are limited to 10 minutes per track. Mono sources produce three layers (no "other").
- The initial UI includes waveform playback, chord timeline, BPM/key, library, JSON-backed analysis details, and layer playback. Guitar/piano fingering diagrams and TXT/CSV/PDF export need implementation before calling the MVP feature-complete.
- Tauri currently wraps the frontend. Production packaging still needs a per-platform FastAPI sidecar build and startup/health-check lifecycle. See `.agents/skills/release-packaging/SKILL.md`.

## Checks

```bash
cd backend && pytest
cd frontend && npm run typecheck && npm run build
```

## License
Choose a license before public distribution. Check the licenses of bundled audio codecs and dependencies before packaging.
