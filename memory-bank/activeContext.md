# Active Context

## Current state
Initial repository scaffold created. The backend has upload, track list/detail, static audio serving, local persistence, tempo/key estimates, and chroma-template chord segmentation. The frontend has library selection, waveform playback, chord timeline seeking, current chord, and progression display. The interface is built with shadcn/ui components (Sidebar, Button, Card, Badge, Alert, Slider, Tooltip, Separator) on Tailwind CSS 4 with the default dark theme; the shadcn sidebar manages library navigation and can collapse on desktop or open as a sheet on mobile.

## Known gaps
- Add a Tauri-managed backend sidecar lifecycle and platform-specific packaging.
- Add tests for API upload, persistence, and audio analysis.
- Add export endpoints/UI for TXT, CSV, PDF.
- Add guitar and piano chord voicing diagrams.
- Improve DSP: explicit bass-register chroma, calibrated confidence, silence/no-chord handling, key-profile robustness, and regression fixtures.
- Add job/progress reporting for long files; current upload analysis is synchronous.
- Add delete/rename library actions and file cleanup policy.

## Next step
Run backend tests and frontend typecheck/build after installing dependencies. Then implement the remaining product requirements in small vertical slices.
