# ChordScope

ChordScope is a local-first desktop music analysis application. It imports complete
songs, estimates tempo/key with digital signal processing (DSP), and provides
waveform playback and local instrument-layer separation.

## Product scope
- Import MP3, WAV, FLAC, and M4A files up to 30 minutes and 500 MB.
- Persistent local audio library and analysis metadata.
- Embedded cover artwork in the library and song header, with the original icons
  as fallback when artwork is missing or unreadable.
- Waveform playback and seeking.
- BPM and key estimates.
- Editable per-song BPM and beat offset, with a playback-synchronized metronome.
- Saved song bookmarks for moments or time ranges, with notes, timeline markers,
  and click-to-seek navigation.
- Editable per-song display names. Rename from the song header or sidebar menu;
  the imported filename and managed audio path remain unchanged.
- Automatic bundled DSP instrument-layer generation for every imported song, with
  Layers selected by default and an Original mix switch available after preparation.
- Per-layer volume sliders (0–100%) in Layers mode. Levels apply immediately and
  stay set while the song is open, including when using Mute, Only, or switching
  playback sources. Reopening the song resets levels to 100%; downloaded WAVs are
  unchanged.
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

- **DSP** (bundled desktop method): harmonic/percussive separation plus mid/side center extraction at
  22.05 kHz. Fast, deterministic, and approximate.
- **htdemucs** (optional local prototype): the HTDemucs model running in an isolated
  CPU worker environment. Produces 44.1 kHz stereo 24-bit layers. It requires an
  explicitly installed model asset; nothing is downloaded at inference time.

Each completed result is an immutable set under
`stems/<track-id>/sets/<set-id>/`, so running a new method never deletes earlier
layers. Model separation supports tracks up to 30 minutes; the internal DSP
comparison remains limited to 10 minutes. See "Current limitations" for quality
expectations.

New imports queue bundled DSP separation automatically. Existing songs without layers
queue it when opened. One song is processed at a time; waiting jobs are saved and
resume after an app restart. Processing interrupted by shutdown is shown as failed
with an explicit retry. Queued songs can be deleted; active jobs must finish before
deletion. Reopening songs with cached layers reuses those layers.

Playback waits for layers to be ready and opens with **Layers** selected. The
**Original mix** remains available after preparation. There is no manual opt-in
separation step. If generation fails, the imported song is retained with an
error message and a retry action. Failed layer playback stops with an error instead of
silently switching sources.

The model worker processes 30-second chunks with one second of surrounding context,
keeps full-track output on disk, and uses one headroom gain for all chunks/layers.
It loads the model once per song and preserves exact frame counts. Chunk boundaries
can introduce artifacts. Large recordings can take substantial CPU time and several
GB of disk space; admission checks estimated output space before inference, and the
worker retains its memory/time limits. The output timeout scales with song length.

#### AI layers mode

The Instrument layers card has a **DSP / AI** method switch. DSP remains the
default and is prepared automatically on import. **AI** runs the local HTDemucs
model (vocals, drums, bass, guitar, piano, other), then the backend checks each
output with librosa: loudness relative to the loudest layer, and the fraction of
spectral energy inside that instrument's usual range. Layers with mostly
out-of-range energy (bleed) are omitted; each kept layer shows a confidence that
is a heuristic, not a calibrated probability. Without the worker interpreter and
verified weights, AI shows as unavailable and DSP keeps working. Nothing is
downloaded automatically.

#### Local model setup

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

## Desktop releases

Pushing a tag beginning with `v` starts the GitHub Actions release workflow. It
builds the native API sidecar and Tauri installers on separate macOS and Windows
runners, collects SHA-256 checksums, and attaches everything to one draft GitHub
release. Review and publish the draft from the repository's Releases page.

After the draft release is created, the workflow opens a **Publish ChordScope
`vX.Y.Z`** pull request. Review the draft assets and merge that PR to publish the
release. The merge workflow verifies that the matching release is still a draft
before making it public. GitHub may suppress the immediate merge event when the
PR was created by Actions, so a scheduled check also promotes merged approval PRs
within five minutes. You can run that promotion manually from Actions if needed.

The workflow can also be started manually for an existing tag from the Actions
page. The tag must already exist in the repository. Builds are native per runner;
the macOS artifact uses the architecture provided by the selected GitHub-hosted
runner and the Windows artifact targets the hosted Windows runner.

Download the unsigned `.app.zip` on macOS or the `.msi`/`-setup.exe` installer
on Windows. macOS releases omit the ad-hoc-signed DMG because macOS reports that
artifact as “damaged.” After extracting the ZIP, Control-click `ChordScope.app`,
choose **Open**, and confirm **Open**. If macOS still blocks it, run
`xattr -dr com.apple.quarantine /path/to/ChordScope.app` once, then open it again.
Release builds include the bundled DSP analyzer and do not require Python or the
optional HTDemucs model runtime. FFmpeg is still used when available for broad
codec support and embedded artwork; WAV files work without a separate Python
installation.

The desktop release uses a shared Web Audio mixer for instrument layers. This
keeps layer timing and volume mixing stable in the packaged Tauri application.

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

Each sidebar song supports right-click and a visible actions menu. Rename opens a
local display-name dialog; Tempo opens or navigates to the song's tempo settings,
where detected timing can be edited or reset; Playback contains Play/Pause and
Layers/Original mix for the open prepared song; Delete uses the existing confirmed
cleanup flow and remains protected by separation jobs.

### Keyboard shortcuts

The keyboard icon in the top bar opens the shortcut reference. When the song page
is focused, these controls are available:

- **Space** — play or pause.
- **Left/Right** — seek five seconds backward/forward.
- **Shift+Left/Right** — seek ten seconds backward/forward.
- **M** — toggle the metronome.
- **L** — switch to Layers.
- **O** — switch to Original mix.
- **?** — open or close the shortcut reference.

Shortcuts ignore text inputs, selects, sliders, buttons, links, menus, and inline
bookmark note editors so they do not interrupt normal editing or accessibility
interaction. Seeking is clamped to the song duration and playback/source commands
use the existing synchronized WaveSurfer and layer playback paths.

Use **Delete song** on a song page and confirm to permanently remove its imported
audio, analysis, saved instrument layers, and separation-job files from ChordScope.
Playback pauses and successful deletion returns to the library. Your original
source file, downloaded exports, and private evaluation records remain untouched.
Deletion is blocked while that song is being separated. If file cleanup fails,
the library entry remains so you can retry; some files may already be removed.
The API exposes this action as `DELETE /tracks/{id}` (204 on success, 404 if
missing, 409 during separation).

The frontend uses React Router with browser history. Vite supports direct song URLs in development and preview; any custom web host must serve `index.html` for frontend routes such as `/tracks/<song-id>`.

### Tempo and metronome

On a song page, use the settings icon in the top **Tempo** card to open a compact
popover, edit BPM and the beat offset, then
choose **Save timing**. Decimal BPM values are supported. The offset is measured in
milliseconds relative to the detected beat grid: positive shifts clicks later,
negative shifts them earlier. Settings are saved separately for each song and
survive restarts. **Reset to detected** clears the override and restores zero user
offset; the original detected tempo and analysis remain preserved.

Use the metronome icon beside the BPM to toggle uniform beat clicks directly.
Its pressed state and tooltip indicate whether it is on. Adjust **Click volume**
in the settings popover independently of the song. Clicks follow playback, pause, and
seeking with both the original mix and instrument layers. Editing BPM affects the
click grid only; it does not change audio speed. The metronome starts off when you
open a song, and its volume is a session control.

New imports detect tempo and beat alignment together. Older songs automatically
receive a one-time background alignment analysis on opening; playback remains
available. Detection failures offer retry. If no beat anchor is found, the UI
explains that manual tempo and offset can align a grid from song time zero.
The grid repeats across the whole song, including before the detected anchor.
This is a constant-tempo estimate, so live performances and tempo changes may
drift. Click scheduling uses the media playback clock and Web Audio with a short
lookahead; device latency and background timer throttling can affect alignment.

`PUT /tracks/{id}/timing` saves `{ "bpm_override": <positive number or null>,
"offset_ms": <signed finite number> }`. `null` restores detected BPM.
`POST /tracks/{id}/timing/detection` starts/idempotently joins legacy alignment
detection; `GET` on the same URL returns its status and updated track. Only one
background alignment analysis is admitted at a time; another song receives 409
and can retry. No audio or analysis leaves the computer.

### Song bookmarks

Open the **Bookmarks** icon in the top metric row (beside Tempo, Musical key, and
Duration). The card shows the saved count; its popover holds the bookmark list,
usage help, and **Add bookmark at…** action to capture the current
playback position, or **drag across empty waveform space** in either direction to
create a range. The note editor opens directly inside the waveform box, with no
separate form. Enter or clicking away saves; Shift+Enter adds a line; Escape cancels
the edit (or discards a new unsaved bookmark). Double-click a saved note to edit it.
Notes are required plain text, up to 4,000 characters.

Right-click a waveform box or use its **⋯ menu** for **Edit note** and **Delete
bookmark**. The compact time-sorted list in the popover provides the same menus for keyboard
access and overlapping bookmarks. Selecting a timestamp or clicking the waveform
region seeks to its start while preserving play/pause, in Layers or Original mix
mode. Ranges do not loop or stop playback at their end.
Choosing Add or Edit note closes the popover and focuses the inline waveform
editor. Closing the popover does not unload waveform markers or bookmark state.

Drag a saved point/range to move it, or drag a range edge to resize it. Time changes
save on release and preserve the note; failed saves restore the prior position.
Dragging is disabled while editing or saving. Times remain within the song and a
range must end after it starts. Overlapping ranges and coincident points are allowed.

Bookmarks are saved locally for each song and survive reloads/restarts; deleting
the song removes its bookmarks. Creating/editing bookmarks does not require layer
preparation to finish; adding/editing in waveform boxes requires a loaded waveform.
Failed saves retain the
draft so it can be retried, and failed deletes retain the saved bookmark.

The API exposes `GET/POST /tracks/{id}/bookmarks` and
`PUT/DELETE /tracks/{id}/bookmarks/{bookmark_id}`. Create/update bodies contain
`start` (seconds), `end` (seconds or `null` for a point), and `note`. Responses
include a bookmark `id`. Reads are sorted by start time; invalid song-relative
times return 422 and missing songs/bookmarks return 404.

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

FFmpeg remains an external prerequisite for broad codec/artwork support. The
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

Set `CHORDSCOPE_DATA_DIR` to override this location. Audio files are stored under `audio/`, retained layer sets under `stems/<track-id>/sets/<set-id>/`, run journals under `separation-jobs/`, model assets and the worker environment under `models/` and `model-runtime/`, private evaluation data under `evaluations/`, and SQLite in `chordscope.sqlite3`.

## Current limitations
- Chord recognition is a transparent DSP baseline, not a studio-grade transcription system. Full mixes contain overlapping instruments, non-chord tones, tuning variation, and ambiguous voicings. Extensions and inversions are estimates and should be shown with confidence.
- Required local HTDemucs preparation produces 44.1 kHz stereo layers with possible
  bleed, missing detail, and chunk-boundary artifacts. Its weights license remains
  unresolved for distribution. Full 30-minute inference time and quality have not
  been benchmarked. The internal DSP comparison uses HPSS and mid/side extraction
  at 22.05 kHz with more bleed. Neither method guarantees isolated stems; a
  near-silent vocal layer means "no isolated vocal content", not "perfect separation".
- The current UI includes waveform playback, BPM/key, library, song deletion, and layer playback. Chord displays are temporarily removed. Guitar/piano fingering diagrams and TXT/CSV/PDF export need implementation before calling the MVP feature-complete.
- Desktop startup/shutdown and per-platform sidecar build commands are implemented. Clean-install testing on Windows/macOS/Linux and public release signing/notarization remain required. See `.agents/skills/release-packaging/SKILL.md`.

## Checks

```bash
cd backend && pytest
cd frontend && npm run typecheck && npm run build
```

## License
ChordScope is released under the [MIT License](LICENSE).

The MIT License covers ChordScope's own source code only. Third-party dependencies keep their own licenses. [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md) lists what ships in desktop builds and what each license requires. That includes LGPL libsndfile and libsoxr in the Python sidecar. Release builds still need a bundled third-party notices file. FFmpeg is not bundled. The optional model weights' license is still unclear upstream.
