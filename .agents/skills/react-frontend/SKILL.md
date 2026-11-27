---
name: react-frontend
description: Build ChordScope's React interface, waveform, chord timeline, playback synchronization, and accessibility.
---

# React Frontend Skill

1. Read `AGENTS.md` and product/system Memory Bank files.
2. Keep API calls in the typed API module. Do not fetch directly from components unless justified.
3. Keep playback time as the source of truth for active chord highlighting and timeline position.
4. Ensure chord blocks are keyboard-accessible buttons with useful labels/tooltips.
5. Clean up WaveSurfer instances and event listeners when tracks change or components unmount.
6. Handle API offline, loading, empty-library, decode-error, and long-analysis states.
7. Do not add external font, analytics, or media dependencies that require network access at runtime.
8. Use strict TypeScript and avoid `any`.
9. Keep the timeline usable for dense chord sequences and long recordings.
10. Run typecheck and production build after UI changes.
