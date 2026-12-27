# Active Context

## Current state
Windows import deadlock fixed (2026-12-27, branch `diag/windows-import-smoke`, not yet
released). On Windows, the packaged v0.1.5 API hung forever on the first import ("Analyzing
track…"). The cause was the desktop owner-watch thread's blocking stdin read: it held a CRT
lock that OpenBLAS DLL initialization (first NumPy import) waited on. `app/desktop.py` now
polls the pipe with `PeekNamedPipe` on Windows. `scripts/smoke_sidecar.py`, which the release
workflow runs on Windows, now imports a generated MP3 and checks that the API exits when the
pipe closes. Windows CI: import analyzed in 29 s, clean exit. Before the fix it timed out after
300 s.

AI layers mode (owner-approved 2026-12-26): the Instrument layers card has a
DSP/AI method switch (session state, DSP default; imports still auto-queue DSP).
AI uses the existing isolated HTDemucs 6-source worker; the backend then scores
each output with `app/analysis/layer_evidence.py` (librosa STFT at 11.025 kHz
mono, one file at a time): presence from RMS vs the loudest layer (−40 dB floor)
× in-band energy fraction per instrument. Layers with band fit < 0.35 are
omitted (never all); kept entries persist `confidence` (capped 0.95),
`presence`, and `band_fit` in the set manifest and show per layer in the UI.
Separator version is `htdemucs6s-evidence-2`, so older model sets are retained
but not reused. AI is available only with the worker interpreter and verified
weights (hash cached by size/mtime); otherwise it reports unavailable with a
"Use DSP layers" action. Validation: backend 109 passed (6 new), Ruff clean,
frontend typecheck/build/6 tests pass; one real 8 s synthetic HTDemucs run
produced drums/bass/other with confidence. Real-song accuracy and the band
thresholds are uncalibrated; drums/other confidence is mostly presence-based.

The project is licensed under MIT (`LICENSE`; declared in `backend/pyproject.toml`,
`frontend/package.json`, and `src-tauri/Cargo.toml`). The third-party license review
(2026-12-22) is in `THIRD_PARTY_LICENSES.md`. It found no conflicts with MIT. LGPL
libsndfile and libsoxr ship in the sidecar, and FFmpeg is not bundled. Releases still need
a bundled notices file, which v0.1.5 builds lack. Model weights are out of scope.

The top bar now includes a keyboard shortcut popover. Space toggles play/pause;
Left/Right seeks 5 seconds; Shift+Left/Right seeks 10 seconds; M toggles the
metronome; L selects Layers; O selects Original mix; ? toggles the reference.
Shortcuts use refs to current playback state and ignore inputs, textareas,
contenteditable bookmark notes, sliders, buttons, links, and menus. Seeking clamps
to the track duration and source/playback actions reuse existing owners. Frontend
build/typecheck and 6 tests pass; the bundle advisory remains. No backend/dependency
change.

Songs now have a separate persisted display name. Rename is available from the
header pencil, sidebar right-click menu, and sidebar ⋯ menu; it updates header and
library labels while preserving `original_name`, stored audio paths, analysis, and
layers. Sidebar menus include Rename, Tempo (Edit tempo/Reset detected), Playback
(Play/Pause and Layers/Original mix when the open song is prepared), and confirmed
Delete. Tempo navigation uses the selected song URL and opens its existing popover.
Validated rename persistence/original-name preservation, nested menu rendering,
tempo navigation/focus, and menu availability. Backend suite now passes 103 tests;
frontend build/typecheck and 6 tests pass. Bundle-size advisory remains.

Bookmarks now has a fourth top-row metric card with the saved count and an icon
opening a popover. The controls/help/list formerly below the waveform are inside
that popover; waveform boxes remain mounted and editable. Add and Edit note close
the popover and preserve focus on the waveform editor; nested menus support
deletion and update the count immediately. Metrics use two columns on smaller
screens and four on larger ones. Browser checks passed for count, list, add/edit
focus handoff, deletion, and persistent waveform overlays. Frontend typecheck/build
and 6 existing tests pass; bundle advisory remains. No backend/dependency change.

Tempo/metronome controls now live in the top Tempo metric card: a direct icon
toggle with pressed state/tooltip, plus a settings icon opening a shadcn popover
for BPM, offset, save/reset, click volume, detection retry, and errors. The large
standalone Tempo & metronome section is removed. Existing detection/persistence
logic remains mounted independently of popover visibility. Browser checks passed
for toggle independence, save/reset, volume keyboard control, Escape dismissal and
focus return. Frontend build/typecheck and 6 existing tests pass; bundle advisory
remains. No backend or dependency change.

Bookmark notes now edit directly inside waveform boxes, without a separate form
or duplicate marker lanes. New point/range editors focus on attachment; Enter/blur
saves, Shift+Enter adds a line, Escape cancels. Double-click or Edit note starts
saved-note editing. Waveform boxes and compact list entries expose right-click and
visible ⋯ menus with Edit note/Delete, built from shadcn/Radix primitives already
installed. React portals into stable region content keep typing focus intact;
move/resize still uses the existing API. Failed inline saves retain typed content.
Browser checks passed for creation/edit/Enter/blur/Shift+Enter/Escape, right-click,
⋯ deletion, and simulated failure recovery. Frontend build/typecheck and 6 existing
tests pass; bundle-size advisory remains. No backend or dependency change.

Bookmarks now support waveform dragging through the installed WaveSurfer Regions
plugin: drag empty space to draft a range with a note, move saved points/ranges,
and resize range edges. Moves save on release without changing the note, roll back
on failure, and are disabled during drafts/pending saves. Existing Add/Edit/list
controls remain available for keyboard access and overlapping regions. No new
dependency or backend change. Browser pointer checks verified creation, point/range
movement, resizing, no duplicate drafts, and rollback on a simulated PUT failure.
Reload restored waveform overlays; reverse selection opened ordered start/end
times, and moving a range against the song start retained its length. Frontend
typecheck/build and all 6 existing tests passed; the bundle-size advisory remains.

Per-song bookmarks now support timestamp points or ranges with plain-text notes.
Users add at the current position, edit times/notes, and delete saved bookmarks.
Numbered rows aligned beneath the main waveform and a time-sorted list seek to the
start while preserving play/pause through App's existing seek path. Ranges are
annotations, without automatic loop/stop. Local SQLite bookmarks persist across
restarts and cascade with song deletion. Notes are required (max 4,000 characters),
times accept seconds/m:ss with millisecond precision, and API validation enforces
finite ordered in-song bounds and song ownership. No new dependency.
Validation: backend suite 95 passed; frontend 6 parsing/scheduler tests and
production TypeScript/Vite build passed. Browser checks confirmed point/range
creation, reload persistence, editing/reordering, deletion, and seek preserving
paused/playing state with synthetic layer playback. Build emits a >500 kB chunk
size advisory; native desktop interaction was not separately exercised.

Layer preparation is now automatic with bundled DSP: imports enqueue DSP automatically, older
songs without layers enqueue on opening, and playback stays disabled until ready.
Layers is the default source; Original mix is an explicit choice after preparation.
Setup/processing failures retain the imported song with retry. FIFO waiting jobs
persist in journals and resume after restart; active interrupted jobs require retry.
Cached sets are reused, queued songs can be deleted, active ones remain protected.
Imports/model separation support 30 minutes (500 MB unchanged); internal DSP stays
at 10 minutes. Model inference streams 30 s chunks with 1 s context through one model,
uses float WAV intermediates and one shared headroom gain, checks disk space, and
retains worker memory/time bounds. Chunk-boundary quality remains approximate.
Validation: full backend suite passed 78 tests before two final focused cases;
the final required-layers/separation/deletion suite passed 21 tests. Frontend
typecheck/build and 4 scheduler tests passed. Browser checks confirmed automatic
preparation of an old song, disabled playback until ready, Layers selected on ready
and reload, and real media elements playing layers with the original clock silent.
A 2-second synthetic inference through the installed HTDemucs worker produced ready
44.1 kHz drums/bass. Chunk-boundary frame/gain tests and a virtual 30-minute schedule
passed; full 30-minute inference and listening benchmarks were not run.

Each instrument layer now has a 0–100% volume slider and percentage readout in
Layers mode. Levels apply immediately through native media volume, stay independent
of mute/solo and metronome volume, and survive source-mode switches while the song
is open. Reopening resets them to 100%. Activity indicators reflect adjusted levels
in Layers mode; downloaded WAVs remain unchanged. No dependency or backend change.
Validation: frontend build/typecheck and 4 existing scheduler tests pass. Browser
keyboard checks with two synthetic layers confirmed Drums at 10% while Bass stays
at 100%, preserved levels through mute/unmute/Only/source switches, and 100% after
reload. Shared slider thumbs now receive accessible labels from their caller.

Tempo is now editable per song with saved decimal BPM and signed millisecond beat
offset, plus reset to detected timing. A uniform-click Web Audio metronome with
independent volume follows the existing WaveSurfer media clock across original and
layer playback, pause, and seeking; audio speed is unchanged. Imports retain a
detected beat anchor. Older songs run one-time background alignment on opening,
with retry on errors and explicit manual alignment when no anchor is found.
SQLite overrides live in an additive `track_timing` table, preserving DSP analysis.
Constant-tempo estimates can drift on variable-tempo recordings; device latency
and background timer throttling limit synchronization. Desktop-native audio on
Windows/Linux/macOS still needs listening validation.
Validation: backend suite 72 passed; final focused timing suite 13 passed; frontend
4 scheduler/grid tests and production TypeScript/Vite build passed; changed Python
files pass Ruff. Browser checks used an isolated synthetic library to confirm
decimal BPM/negative offset save/reload/reset, original playback seek/pause,
and clicks during synthetic layer playback with the original clock muted.
An existing separation-supervision test emitted a process-exit thread warning
during the full suite, without a test failure.

The Tauri desktop window now owns a private backend process: `make desktop` starts
the window/Vite and its own loopback API on an OS-assigned port. A readiness JSON
message follows API startup; React waits for its URL through a fixed Rust command.
Closing the window or quitting closes stdin, requests graceful API shutdown and
cleans up workers; EOF also handles wrapper loss, with bounded forced teardown
if synchronous analysis blocks the event loop. Browser development stays separate.
`make desktop-build` builds a PyInstaller sidecar for the native Rust target and
uses the release config to embed it alongside bundled frontend assets. FFmpeg and
optional model assets/runtime are external. Cross-platform clean installs and
signing/notarization remain unvalidated.
Validation on macOS arm64: 59 backend tests passed; the standalone ~90 MB API
binary built and passed both lifecycle tests (ready/EOF shutdown and startup
cancellation), including a synthetic WAV upload through packaged DSP. Frontend
production build, typecheck, Ruff and Rust formatting passed. Rust 1.100.1 and
the release Tauri build succeeded after using the owner's local proxy for Cargo
downloads (proxy settings were process-local). The ~100 MiB app is at
`src-tauri/target/release/bundle/macos/ChordScope.app`. A packaged launch with a
temporary library verified healthy API startup and application quit: the wrapper
and observed child processes exited and `lsof` confirmed its API port was free.
Visual UI interaction, closing via the window button, active model-job shutdown,
and clean installs on other machines/OSes still need validation. No DMG was built.

Embedded artwork now replaces the library music icon and song-header waveform
icon when available. `/tracks/{id}/cover` extracts attached pictures through the
existing FFmpeg/FFprobe installation and serves a bounded PNG with browser caching.
No new dependency, persisted image, or schema migration; existing songs receive
`cover_url` on read. Missing/corrupt artwork or tool/load failures preserve the
original icon layout. Artwork stays local and is deleted with the imported audio.

Song pages now have a confirmed **Delete song** action backed by
`DELETE /tracks/{id}`. It pauses playback, removes the imported copy, analysis,
legacy/retained stems and matching separation-job directories, then returns to the
library. Separation admission and deletion share the stem-service lock; busy songs
return 409. File cleanup precedes the database delete, so failures retain the
record for retry (files may be partially removed). External originals, exports,
and private evaluations are retained. No schema migration or new dependency.

Chord features are temporarily removed at the owner's request: no current-chord
card, chord count, timeline, progression, or chord confidence messaging. New imports
skip chord detection and retain empty `chords`/`progression` fields for compatibility.
Existing stored analyses remain intact but their chord data is ignored by the UI.
The dormant chord estimator and its regression tests remain available for future
work. The current UI provides the local library, WaveSurfer playback, tempo/key
estimates, instrument layers, and deletion, built with shadcn/ui on Tailwind CSS 4.

A layer-separation slice is implemented on `feat/stem-separation`: `POST /tracks/{id}/stems` runs a background DSP job (HPSS + mid/side center extraction at 22.05 kHz), caches `vocals`, `drums`, `bass`, and `other` WAVs plus a manifest under the app data directory, and `GET /tracks/{id}/stems` reports progress or the cached result. The UI adds an Instrument layers card with an original/layered playback switch and per-layer mute; layered playback uses one media element per stem synchronized to a silent WaveSurfer clock.

Songs now use React Router URLs at `/tracks/:trackId`. Importing a song or selecting a library link navigates to its URL; reloading and browser Back/Forward load the song from the local API. Unknown URLs and missing song IDs have 404 pages. API failures show a retry action rather than a 404. These changes and layer separation were merged into `main` in commit `94141c8`; further routing checks and documentation are on `main`.

## Known gaps
- Shipped separation remains approximate DSP. On 2026-12-01 the owner approved an optional local pretrained-separation prototype; `specs/001-local-model-separation/` now contains the validated spec, research, implementation plan, data model, contracts, and validation guide. The design selects Demucs 4.1.0 / HTDemucs in an isolated Python 3.11 CPU worker, immutable retained sets, and private evaluation on the three library tracks. Chord, key, and tempo analysis remain deterministic and independent. No model is installed or validated; the principle II exception is recorded in the plan and must be carried into review. Upstream weight licensing is unclear for distribution; scope remains a private prototype.
- Model preparation supports 30-minute recordings with bounded chunks; real
  30-minute model runtime and listening quality are not yet benchmarked. Internal
  DSP comparison retains its 10-minute limit.
- Per-layer mute, "Only" playback, and session volume sliders are implemented.
- Each ready layer can be downloaded as its stored lossless WAV via `?download=1`, which adds an attachment filename derived from the song and layer. Downloads are never re-encoded.
- Layered playback is drift-corrected to roughly 80 ms, not sample-accurate.
- Validate desktop builds/clean installs on each target OS and add public-release signing/notarization.
- Add tests for API upload, persistence, and broader audio analysis.
- Add export endpoints/UI for TXT, CSV, PDF.
- Add guitar and piano chord voicing diagrams.
- Improve DSP: explicit bass-register chroma, calibrated confidence, silence/no-chord handling, key-profile robustness, and regression fixtures.
- Add job/progress reporting for upload analysis; separation already has a job model.
- Add rename library actions; song deletion and managed audio/stem cleanup are implemented.
- Frontend test suite and accessibility review are still missing.

## Next step
Implement the generated `specs/001-local-model-separation/tasks.md`: shared preservation/job foundation, playable US1 prototype, US2 recovery/integrity, then US3 private owner comparison. Check available disk space before isolated environment setup (~7.6 GiB free observed during planning), resolve the worker lock, and validate a short model smoke run before full songs. The local UI uses the pinned 6-source HTDemucs model per track, omitting near-silent layers; DSP remains as an internal comparison baseline.
