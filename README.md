# ChordScope

ChordScope is a local-first desktop music analysis application. It imports complete
songs, estimates tempo/key with digital signal processing (DSP), and provides
waveform playback and local instrument-layer separation.

## Product scope
- Import MP3, WAV, FLAC, and M4A files.
- Persistent local audio library and analysis metadata.
- Embedded cover artwork in the library and song header, with the original icons
  as fallback when artwork is missing or unreadable.
- Waveform playback and seeking.
- BPM and key estimates.
- On-demand, local layer separation: estimated vocals, drums, bass, and other layers with an original/layered playback switch and per-layer mute.
- Guitar/piano voicing views and TXT/CSV/PDF export are planned UI/product features; the starter implementation marks these as follow-up work rather than pretending they are complete.

Chord detection and all chord displays are temporarily disabled because the
estimates were not useful enough. New imports skip chord detection; existing saved
analyses remain unchanged, but their chord data is not displayed. The estimator
code is retained for future improvements.

## Architecture
- Tauri 2: desktop shell.
- React 19 + TypeScript + Vite + Tailwind CSS 4 + shadcn/ui: interface.
- FastAPI: local HTTP API.
- Librosa + NumPy + SciPy: offline audio analysis and deterministic layer separation.
- SQLite: track metadata and analysis JSON.
- Local filesystem: original audio, cached stem WAVs, and exports.

The API binds to `127.0.0.1` only. No account, cloud service, remote inference API, or LLM is used.

### Layer separation

`POST /tracks/{id}/stems?method=dsp|htdemucs` starts a background job and
`GET /tracks/{id}/stems?method=...` reports progress or the retained result.
`GET /separation-methods` reports which methods are available.

- **DSP** (default): harmonic/percussive separation plus mid/side center extraction at
  22.05 kHz. Fast, deterministic, and approximate.
- **htdemucs** (optional local prototype): the HTDemucs model running in an isolated
  CPU worker environment. Produces 44.1 kHz stereo 24-bit layers. It requires an
  explicitly installed model asset; nothing is downloaded at inference time.

Each completed result is an immutable set under
`stems/<track-id>/sets/<set-id>/`, so running a new method never deletes earlier
layers. Tracks longer than 10 minutes are rejected. See "Current limitations" for
quality expectations.

#### Optional local model setup

The worker is intentionally separate from the analysis environment so chord, key and
tempo results stay deterministic. On macOS arm64:

```bash
export CHORDSCOPE_DATA_DIR="${CHORDSCOPE_DATA_DIR:-$HOME/Library/Application Support/ChordScope}"
python3.11 -m venv "$CHORDSCOPE_DATA_DIR/model-runtime/htdemucs-py311"
"$CHORDSCOPE_DATA_DIR/model-runtime/htdemucs-py311/bin/python" -m pip install \
  torch==2.8.0 demucs==4.1.0 soundfile==0.13.1

cd backend
"$CHORDSCOPE_DATA_DIR/model-runtime/htdemucs-py311/bin/python" \
  -m app.separation.assets install --model htdemucs_6s --data-root "$CHORDSCOPE_DATA_DIR"
```

If the download is unreliable, place the pinned asset manually at
`models/htdemucs_6s/5c90dfd2.safetensors`; the installer verifies its SHA-256 before use.
Then record the interpreter in `.env.local` (gitignored) so `make dev` picks it up:

```text
CHORDSCOPE_MODEL_PYTHON=/absolute/path/to/model-runtime/htdemucs-py311/bin/python
```

The upstream project states that the **weights license is unclear**. This model path is
a private local experiment, not a redistribution-ready feature.

## Requirements
- Python 3.11+
- Node.js 20+
- Rust stable and the Tauri 2 platform prerequisites
- FFmpeg available on PATH for broad MP3/M4A/FLAC decoding support

Install Rust with `rustup` if it is not already available:

```bash
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
source "$HOME/.cargo/env"
```

Validate the installation before building the desktop app:

```bash
rustup --version
rustc --version
cargo --version
rustup show
```

## Development

### Quick start (macOS/Linux)

The repository root has a `Makefile` that runs both dev servers together:

```bash
make install   # create the backend venv and install backend/frontend dependencies
make dev       # backend on http://127.0.0.1:9477 + Vite UI on http://localhost:9441
```

Use `make dev-backend` or `make dev-frontend` to run only one side. The manual steps below are equivalent.

### 1. Start the API

```bash
cd backend
python -m venv .venv
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -e '.[dev]'
uvicorn app.main:app --host 127.0.0.1 --port 9477 --reload
```

### 2. Start the web UI

```bash
cd frontend
npm install
npm run dev
```

Open the Vite URL. The UI expects the API at `http://127.0.0.1:9477`.

Cover artwork is read on demand from the imported audio using FFmpeg/FFprobe and
served as a local PNG thumbnail. Existing library songs work without reimporting.
No online artwork lookup is performed. If the file has no embedded picture,
FFmpeg is unavailable, or loading fails, the current music/waveform icons remain.

Each song has a URL at `/tracks/<song-id>`. Importing a song opens that URL; library links, browser Back/Forward, and refreshing the page restore the corresponding song from local storage. Unknown URLs and missing songs show a 404 page with a link back to the library. API connection failures show a retry action. Refresh restores the selected song, with playback paused at the start.

Use **Delete song** on a song page and confirm to permanently remove its imported
audio, analysis, saved instrument layers, and separation-job files from ChordScope.
Playback pauses and successful deletion returns to the library. Your original
source file, downloaded exports, and private evaluation records remain untouched.
Deletion is blocked while that song is being separated. If file cleanup fails,
the library entry remains so you can retry; some files may already be removed.
The API exposes this action as `DELETE /tracks/{id}` (204 on success, 404 if
missing, 409 during separation).

The frontend uses React Router with browser history. Vite supports direct song URLs in development and preview; any custom web host must serve `index.html` for frontend routes such as `/tracks/<song-id>`.

### Desktop app

With dependencies and Rust installed, open the desktop window with one command:

```bash
make desktop
```

The window starts its own API on an available `127.0.0.1` port, waits for readiness,
and connects the UI automatically. Closing the window (including on macOS) or
quitting ChordScope stops its API and active model workers. Interrupted separation
is marked as failed; completed songs and layer sets remain saved. The API also
stops if the desktop process crashes. Startup failures appear inside the window.
The desktop API does not attach to or stop an independently started browser API.

In development, Tauri starts Vite on port 9441 and stops it on exit. Stop a running
`make dev` session before `make desktop`, since both use that frontend port.
`make dev` remains available for browser development.

To build a double-clickable application/installer for the current OS and architecture:

```bash
backend/.venv/bin/python -m pip install -e './backend[packaging]'
make desktop-build
```

The build embeds the frontend and bundles a standalone Python API; installed apps
need neither a Vite server nor a system Python. Outputs are under
`src-tauri/target/release/bundle/` (macOS `.app`/`.dmg`, Windows installer, or Linux
packages). Build separately on each target OS/architecture. On Windows, use
`backend\.venv\Scripts\python.exe scripts/build_sidecar.py`, then run
`npm run tauri -- build --config tauri.release.conf.json` in `frontend/`.
The sidecar script writes a SHA-256 checksum beside its target-triple binary.
Always use the release config when packaging so the API executable is included.

FFmpeg remains an external prerequisite for broad codec/artwork support. The optional
model runtime and verified weights remain separately installed; the desktop API
automatically finds `model-runtime/htdemucs-py311` in the application data directory,
or uses `CHORDSCOPE_MODEL_PYTHON` when set. No model is included in the installer.
macOS desktop launches also search `/opt/homebrew/bin` and `/usr/local/bin` for
locally installed FFmpeg. Public distribution still needs signing/notarization,
dependency/codec license review, and clean-install validation on all three OSes.

## Local data
By default, data is stored in:
- Windows: `%LOCALAPPDATA%/ChordScope/`
- macOS: `~/Library/Application Support/ChordScope/`
- Linux: `$XDG_DATA_HOME/chordscope/` or `~/.local/share/chordscope/`

Set `CHORDSCOPE_DATA_DIR` to override this location. Audio files are stored under `audio/`, retained layer sets under `stems/<track-id>/sets/<set-id>/`, run journals under `separation-jobs/`, optional model assets and the worker environment under `models/` and `model-runtime/`, private evaluation data under `evaluations/`, and SQLite in `chordscope.sqlite3`.

## Current limitations
- Chord recognition is a transparent DSP baseline, not a studio-grade transcription system. Full mixes contain overlapping instruments, non-chord tones, tuning variation, and ambiguous voicings. Extensions and inversions are estimates and should be shown with confidence.
- Layer separation has two methods. The default DSP estimate uses HPSS and mid/side center extraction at 22.05 kHz: vocals and other centered instruments share the center layer, drum separation can smear cymbals, and the "other" layer carries wide/ambient content. The optional local HTDemucs prototype produces 44.1 kHz stereo layers with less cross-instrument bleed but is slower (roughly 0.4× real time on this machine), uses about 1.6 GB of RAM, carries an unresolved weights license, and still leaves artefacts. Neither method guarantees isolated stems; a near-silent vocal layer means "no isolated vocal content", not "perfect separation".
- The current UI includes waveform playback, BPM/key, library, song deletion, and layer playback. Chord displays are temporarily removed. Guitar/piano fingering diagrams and TXT/CSV/PDF export need implementation before calling the MVP feature-complete.
- Desktop startup/shutdown and per-platform sidecar build commands are implemented. Clean-install testing on Windows/macOS/Linux and public release signing/notarization remain required. See `.agents/skills/release-packaging/SKILL.md`.

## Checks

```bash
cd backend && pytest
cd frontend && npm run typecheck && npm run build
```

## License
Choose a license before public distribution. Check the licenses of bundled audio codecs and dependencies before packaging.
