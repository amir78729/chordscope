# Active Context

## Current state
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
- Separation is rejected above 10 minutes; no chunked long-track processing yet.
- Per-layer mute and "Only" playback are implemented; per-layer volume faders are not.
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
