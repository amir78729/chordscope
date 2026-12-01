# Active Context

## Current state
The repository scaffold has upload, library, track detail, static audio serving, local persistence, tempo/key estimates, and chroma-template chord segmentation. The frontend has library selection, WaveSurfer playback, chord timeline seeking, current chord, and progression display, built with shadcn/ui on Tailwind CSS 4.

A layer-separation slice is implemented on `feat/stem-separation`: `POST /tracks/{id}/stems` runs a background DSP job (HPSS + mid/side center extraction at 22.05 kHz), caches `vocals`, `drums`, `bass`, and `other` WAVs plus a manifest under the app data directory, and `GET /tracks/{id}/stems` reports progress or the cached result. The UI adds an Instrument layers card with an original/layered playback switch and per-layer mute; layered playback uses one media element per stem synchronized to a silent WaveSurfer clock.

Songs now use React Router URLs at `/tracks/:trackId`. Importing a song or selecting a library link navigates to its URL; reloading and browser Back/Forward load the song from the local API. Unknown URLs and missing song IDs have 404 pages. API failures show a retry action rather than a 404. These changes and layer separation were merged into `main` in commit `94141c8`; further routing checks and documentation are on `main`.

## Known gaps
- Trained-model separation is intentionally out of scope; DSP layers are approximate.
- Separation is rejected above 10 minutes; no chunked long-track processing yet.
- Per-layer volume/solo and layer export are not implemented.
- Layered playback is drift-corrected to roughly 80 ms, not sample-accurate.
- Add a Tauri-managed backend sidecar lifecycle and platform-specific packaging.
- Add tests for API upload, persistence, and broader audio analysis.
- Add export endpoints/UI for TXT, CSV, PDF.
- Add guitar and piano chord voicing diagrams.
- Improve DSP: explicit bass-register chroma, calibrated confidence, silence/no-chord handling, key-profile robustness, and regression fixtures.
- Add job/progress reporting for upload analysis; separation already has a job model.
- Add delete/rename library actions and file/stem cleanup policy.
- Frontend test suite and accessibility review are still missing.

## Next step
Review the layer-separation branch, run the full backend and frontend checks, then continue with the remaining product requirements in small vertical slices.
