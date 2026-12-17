# Implementation Status

This is an initial runnable development scaffold, not a finished cross-platform release.

## Implemented in this scaffold
- FastAPI service with health, upload, library, and track-detail endpoints.
- Persistent local audio files and SQLite metadata.
- Supported extension validation for MP3/WAV/FLAC/M4A and 500 MB upload cap.
- Librosa-based duration, BPM, key, and chord estimates.
- Chroma chord templates for triads, seventh chords, suspensions, and selected extensions.
- Basic bass-informed slash-chord estimation and no-chord detection.
- React library, upload flow, WaveSurfer playback, chord timeline, seeking, active chord, and progression list.
- React Router song URLs (`/tracks/:trackId`), selection restored on refresh, browser Back/Forward, missing-song and unknown-page 404 views, and retry for song-loading errors.
- On-demand, cached layer separation (`vocals`, `drums`, `bass`, `other`) with background progress, original/layered playback switch, and per-layer mute.
- shadcn/ui component layer with collapsible sidebar, cards, buttons, badges, alerts, slider, and tooltips.
- Tauri 2 desktop shell project and cross-platform packaging guidance.
- `AGENTS.md`, Memory Bank, skills, product specification, and backend unit tests.

## Not implemented yet
- Tauri-managed FastAPI sidecar startup, readiness checks, and shutdown.
- Standalone Windows/macOS/Linux installers and signing/notarization.
- Native file picker integration; current upload uses the browser file input.
- Guitar chord fingering diagrams and piano voicing diagrams.
- TXT, CSV, and PDF export actions.
- Track rename/delete, re-analysis, and analysis progress/cancellation.
- Background job processing for upload analysis and chord detection; separation already runs as a background job.
- Calibrated confidence, richer alternative chord candidates, and broad real-song evaluation.
- Trained-model source separation and separation of tracks longer than 10 minutes.
- Per-layer volume/solo controls, layer export, and drift-free sample-accurate layer mixing.
- Full frontend test suite and accessibility review.

## Verification performed
- Backend pytest: 14 passed (including synthetic separation and API/caching tests).
- Ruff check/format passed for the new separation, stem service, storage, and test files. Pre-existing E501/B008 findings remain in `analysis/audio.py`, `analysis/chords.py`, and the upload handler.
- Frontend `npm run typecheck` and `npm run build` completed successfully.
- Routing verified in Chrome on the then-current dev port (`localhost:5173`, now `localhost:9441`): library links, direct song URL and refresh, Back/Forward between songs, missing-song 404, unknown-route 404, and a simulated 503 followed by a successful retry. Import navigation was verified using a mocked upload response, without adding test audio to the user's library.
- Browser smoke test: uploaded a 30-second stereo WAV, ran separation to `ready`, switched to Layers, muted one layer, and confirmed the four stem files and the silent WaveSurfer clock element were requested/played with the expected mute state.

## Important accuracy note
The DSP recognizer is a baseline. A synthetic C-major test passes, but this does not establish accuracy on full commercial mixes. Extensions and inversions must be treated as estimates.

Layer separation is also approximate. It is HPSS plus mid/side center extraction, not a trained stem model: centered instruments share the vocal layer, drum separation can smear cymbals, and "other" carries wide/ambient content. The four layers reconstruct the decoded mix, but they are not studio stems.
