# System Patterns

## High-level architecture

```mermaid
flowchart LR
  User --> Tauri[Tauri desktop shell]
  Tauri --> React[React + TypeScript UI]
  React -->|127.0.0.1 HTTP| API[FastAPI local API]
  API --> DSP[Librosa / NumPy / SciPy]
  API --> Stems[Background stem jobs]
  Stems --> DSP
  API --> DB[(SQLite metadata + analysis)]
  API --> FS[(Local audio + stems + exports)]
  React -->|per-layer media elements| FS
```

## Boundaries
- UI code calls typed API functions. It does not implement audio DSP.
- DSP functions accept arrays/sample rates and return serializable analysis data. Separation returns in-memory stem arrays; the service layer owns WAV writing.
- `app/stems.py` owns the in-memory job registry, progress, and cached-manifest lifecycle. Jobs run in daemon threads in the single local API process.
- Storage owns data-directory resolution, SQLite access, stem directories, manifest persistence, and path validation. Track IDs are validated as UUIDs before they become paths.
- HTTP handlers validate inputs, call analysis/storage, and map errors to HTTP responses.
- Tauri owns desktop process lifecycle. It launches a venv API in development or
  a sibling packaged executable in production. The API reserves its own loopback
  socket, reports readiness over stdout, and exits when its private stdin closes.
  Rust owns the process and shutdown deadline; React waits for its URL over IPC
  before mounting routes. Closing the main window also exits on macOS. Installed
  frontend assets run inside the webview without a separate frontend server.

## Frontend UI
- React Router's `BrowserRouter` maps `/` to the library/import screen, `/tracks/:trackId` to a song loaded by ID, and `*` to a 404 page. Track routes are keyed by ID so playback and pending requests clean up on navigation. API 404 responses show a missing-song page; connectivity/server failures offer retry.
- Styling uses Tailwind CSS 4 with shadcn/ui semantic tokens (`background`, `foreground`, `card`, `sidebar`, etc.). Dark mode is enabled by the `dark` class on `<html>`.
- Use shadcn primitives from `frontend/src/components/ui` (Button, Card, Sidebar, Badge, Alert, Slider, Tooltip, Separator, etc.) before writing custom wrappers.
- Add new shadcn components with `npx shadcn@latest add <name>` from `frontend/`; `components.json` records the radix-nova preset and `@/*` alias.
- Keep custom visualizations (waveform, chord timeline) lightweight and token-based; they are not shadcn primitives.
- Do not add remote fonts or component CDNs. All fonts and packages are bundled locally.
- `useStemPlayback` owns per-layer media elements, mute state, and mode transitions. WaveSurfer remains the single clock: in layers mode it plays the original at volume 0 and the hook aligns each stem to its time (80 ms tolerance).

## Persistence
- Original audio files use generated UUID filenames, not user-provided paths.
- SQLite stores metadata and JSON analysis output.
- Cached stems live in `stems/<track-id>/` with a `manifest.json` containing separator version, sample rate, and public URLs. Manifest presence means "ready" across restarts.
- `CHORDSCOPE_DATA_DIR` overrides platform-native data paths.
