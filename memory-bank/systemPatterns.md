# System Patterns

## High-level architecture

```mermaid
flowchart LR
  User --> Tauri[Tauri desktop shell]
  Tauri --> React[React + TypeScript UI]
  React -->|127.0.0.1 HTTP| API[FastAPI local API]
  API --> DSP[Librosa / NumPy / SciPy]
  API --> DB[(SQLite metadata + analysis)]
  API --> FS[(Local audio + exports)]
```

## Boundaries
- UI code calls typed API functions. It does not implement audio DSP.
- DSP functions accept arrays/sample rates and return serializable analysis data.
- Storage owns data-directory resolution and SQLite access.
- HTTP handlers validate inputs, call analysis/storage, and map errors to HTTP responses.
- Tauri owns desktop process lifecycle. Production should launch and supervise a packaged FastAPI sidecar bound only to loopback.

## Frontend UI
- Styling uses Tailwind CSS 4 with shadcn/ui semantic tokens (`background`, `foreground`, `card`, `sidebar`, etc.). Dark mode is enabled by the `dark` class on `<html>`.
- Use shadcn primitives from `frontend/src/components/ui` (Button, Card, Sidebar, Badge, Alert, Slider, Tooltip, Separator, etc.) before writing custom wrappers.
- Add new shadcn components with `npx shadcn@latest add <name>` from `frontend/`; `components.json` records the radix-nova preset and `@/*` alias.
- Keep custom visualizations (waveform, chord timeline) lightweight and token-based; they are not shadcn primitives.
- Do not add remote fonts or component CDNs. All fonts and packages are bundled locally.

## Persistence
- Original audio files use generated UUID filenames, not user-provided paths.
- SQLite stores metadata and JSON analysis output.
- `CHORDSCOPE_DATA_DIR` overrides platform-native data paths.
