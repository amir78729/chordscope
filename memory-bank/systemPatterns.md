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
- Imports automatically enqueue `htdemucs`; opening a legacy song enqueues missing
  layers. A FIFO queue shares the existing separation/deletion lock and runs one
  job at a time. Queued journals are restored at startup; interrupted active jobs
  retain an error/retry state. Shutdown prevents dispatching the next queued job.
  Cached sets are reused idempotently; queued songs may be removed safely.
- Storage owns data-directory resolution, SQLite access, stem directories, manifest persistence, and path validation. Track IDs are validated as UUIDs before they become paths.
- Bookmark HTTP schemas reject invalid/nonfinite/negative times, empty/oversized
  notes, and reversed ranges. Storage checks duration and song ownership inside
  the save transaction. UUID-scoped CRUD uses parameterized SQL; song deletion
  cascades through bookmarks. Notes are rendered as plain React text.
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
- Per-layer session volume (0–1) also belongs to `useStemPlayback` and is applied
  through native media-element volume. Layer sliders expose 0–100% in Layers mode;
  mute/solo and original/layers switching preserve levels. No persistence or gain
  boost; levels reset when the song route unmounts. Activity indicators scale by
  the layer volume in Layers mode; downloads retain their original audio.
- Playback is gated until model layers are ready. `useStemPlayback` defaults to
  Layers, silences the WaveSurfer original clock, and starts all layer media before
  the clock. A playback failure stops with an error and preserves the selected
  source. Original mix is available as an explicit choice after preparation.
- `Bookmarks` owns the loaded list, inline note edit, and serialized mutations.
  Its compact top metric card shows count and a popover containing Add/help/list;
  state and waveform portals stay mounted with the popover closed. Add/Edit note
  closes the popover without returning focus to its trigger, allowing the inline
  waveform editor to receive focus.
  `BookmarkBox` renders note editors and Radix context/dropdown menus, both through
  React portals in WaveSurfer's region content and in a compact time-sorted list.
  Enter/blur saves, Shift+Enter adds a line, Escape cancels; saved notes use double
  click or Edit note. Delete is a menu action. Range ends remain annotations.
  Pending requests abort on route unmount; failed mutations preserve local data.
- `useBookmarkRegions` adapts the installed WaveSurfer Regions plugin to bookmark
  state. Dragging empty waveform space opens a range draft; saved point/range
  overlays move/resize and use the same bookmark PUT endpoint on release. The
  bookmark component owns persistence, rollback/error handling, and drafts.
  Region pointer events do not bubble into new selection; plugin/listeners clean
  up on waveform teardown. Region content hosts remain stable during typing so
  focus/selection survive state updates. Menus use body portals for styling outside
  WaveSurfer's shadow DOM; note controls use inline styles inside it. The list menus
  provide keyboard access without a separate editing form.
- `track_names` is an additive local override table keyed by track UUID. It stores
  display name only; `original_name`, generated storage filename, analysis, and
  layer paths remain immutable. `SongMenu` wraps each sidebar link with Radix
  context/dropdown menus and nested Tempo/Playback submenus. App routes actions to
  the existing rename, timing, playback, and delete owners. Tempo actions for a
  different song navigate with `?panel=tempo`; the Tempo card consumes that query
  to open its popover and focus BPM.
- `useMetronome` follows the same WaveSurfer media clock in either playback mode.
  A Web Audio scheduler queues uniform clicks with 120 ms lookahead, corrects for
  reported output latency, and cancels on pause, seeking, stalls, timing changes,
  or unmount. The click gain is independent of original/layer volume.
- `TempoControls` is the top Tempo metric card. It keeps timing detection/save state
  mounted, exposes a direct icon metronome toggle, and portals settings into a
  shadcn popover. Closing settings does not stop clicks or reset timing drafts.
- App installs one stable window keydown listener for audio shortcuts and stores
  current actions/state in a ref to avoid stale closures. It exits early for text
  editing and interactive controls, then delegates play, seek, metronome, and source
  changes to existing playback owners. The top-bar shortcut popover is reference
  UI only; it does not duplicate command logic.

## Persistence
- Original audio files use generated UUID filenames, not user-provided paths.
- SQLite stores metadata and JSON analysis output.
- An additive `bookmarks` table stores UUID, track foreign key, start/end seconds,
  and note, indexed by track/start. Null end means point; non-null means range.
  Foreign-key cascade removes bookmarks with their song without changing analysis.
- `track_timing` stores nullable user BPM overrides and signed millisecond offsets
  separately from detected values. It references tracks with cascading deletion;
  creation is additive for existing libraries. Public `bpm` is the effective tempo,
  `detected_bpm` and analysis retain the original. `beat_offset` in analysis is the
  detected anchor in seconds (`null` means no anchor; absent means legacy).
- `app/timing.py` admits one daemon-thread legacy alignment analysis at a time,
  with start/status HTTP endpoints, retry on failure, and transactional alignment
  updates that preserve user edits and cannot resurrect deleted songs. Interrupted
  detection is retried when the song opens after restart; playback stays available.
- Cached stems live in `stems/<track-id>/` with a `manifest.json` containing separator version, sample rate, and public URLs. Manifest presence means "ready" across restarts.
- `CHORDSCOPE_DATA_DIR` overrides platform-native data paths.
