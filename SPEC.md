# ChordScope — Product and Technical Specification

## 1. Product goal

A desktop tool that helps one person inspect the harmony of complete songs. The core interaction is audio playback synchronized with a waveform and a chord timeline.

## 2. Confirmed constraints

- Windows, macOS, Linux.
- Tauri desktop shell.
- React + TypeScript UI.
- FastAPI + Python analysis service.
- Single user; runs locally.
- Persistent local audio and metadata.
- MP3, WAV, FLAC, M4A import.
- Chord, key, and tempo analysis use traditional DSP; no LLM or cloud inference. An optional private local pretrained-separation prototype was explicitly approved on 2026-12-01; see `specs/001-local-model-separation/spec.md`. This exception does not change musical analysis or the shipped default.

## 3. Functional requirements

### Library and import

- Import supported audio files through a native file picker.
- Enforce a configurable maximum file size and validate the actual decoder result.
- Copy the original file into an app-managed data directory using a generated ID.
- Keep the original filename as display metadata only.
- List, open, rename, and delete tracks. Delete must remove both DB row and stored audio after confirmation.

### Analysis

- Estimate chords over time, including major/minor, diminished/augmented, suspended, sixth, seventh, ninth, eleventh, thirteenth, and slash-chord/inversion candidates.
- Estimate BPM and musical key.
- Extract a deduplicated chord progression.
- Provide a confidence/quality indicator and an explicit no-chord state.
- Keep raw evidence and algorithm version in stored analysis metadata to support later re-analysis.

### Playback and timeline

- Render a waveform for the selected song.
- Render chord blocks on a shared time axis.
- Keep current-time marker, current chord, and playback position synchronized.
- Clicking a chord block seeks to its start time.
- Support play, pause, seek, and keyboard access.
- Offer an original-mix / layered playback switch when cached layers exist.
- Mute individual layers during layered playback without losing transport synchronization.

### Layer separation

- Run separation on demand, not automatically at import.
- Shipped separation uses deterministic local DSP: harmonic/percussive separation plus mid/side center extraction. A separately approved optional local pretrained-separation prototype is specified and planned in `specs/001-local-model-separation/`; it is not implemented yet.
- Produce estimated vocals, drums, bass, and other layers for stereo sources; mono sources produce three layers without "other".
- Cache layer files locally with a separator version and reuse them across sessions.
- Report progress, reject tracks longer than the configured limit, and surface failures without breaking original playback.
- Keep layered playback aligned with the waveform and chord timeline; muting a layer must not desynchronize the rest.
- Label the result as an estimate and document bleed between layers.

### Chord voicings

- Show playable guitar voicings and piano note layouts for detected chord labels.
- Distinguish a theoretical chord symbol from a selected instrument voicing. A chord can have many valid voicings.
- For slash chords, show the requested bass note where the selected voicing supports it.
- Mark unavailable or impractical voicings rather than inventing a fingering.

### Export

- TXT: readable chord chart with timestamps, key, BPM, and progression.
- CSV: one row per chord segment with start, end, chord, confidence.
- PDF: printable chord chart and track summary.
- Exports are generated locally and saved to the user-selected location.

## 4. Non-functional requirements

- No network dependency for normal use after installation.
- Bind the API to loopback only.
- Persist user data across restarts and app upgrades.
- Do not overwrite or modify source audio.
- Handle long-running analysis with visible progress and cancellation in a later iteration.
- Avoid blocking the UI during analysis.
- Keep DSP deterministic for a fixed dependency/model-free configuration.

## 5. Analysis design

### Baseline pipeline

1. Decode to mono float audio at a fixed analysis sample rate.
2. Estimate duration and loudness.
3. Extract harmonic component where useful.
4. Compute CQT/chroma features for harmonic content.
5. Compute low-frequency chroma evidence for bass note candidates.
6. Score explicit chord templates with a complexity penalty.
7. Detect no-chord/silence frames.
8. Smooth frame labels into segments without erasing short passing chords.
9. Estimate key and tempo.
10. Return timestamps, labels, heuristic confidence, and algorithm version.

### Accuracy caveat

A stereo full mix can contain several simultaneous notes and instruments. Chroma-template matching can confuse extensions, inversions, suspensions, and passing tones. Confidence must be described as a heuristic ranking score until calibrated on a representative, licensed dataset. Deterministic DSP layer separation is implemented with HPSS plus mid/side center extraction. An optional local pretrained-separation prototype is approved and planned; trained transcription and model-based musical analysis remain outside that exception. Neither approach guarantees perfect isolation.

## 6. Proposed data model

`Track`: id, original_name, stored_name, format, duration, sample_rate, channels, created_at, updated_at, analysis_status.

`Analysis`: track_id, algorithm_version, bpm, bpm_confidence, key, key_confidence, created_at.

`ChordSegment`: analysis_id, start_seconds, end_seconds, chord_symbol, bass_note, confidence, alternatives_json.

`StemSet`: track_id, separator_version, sample_rate, created_at, and one cached WAV per layer (id, label, file).

`Export`: optional export history, file path, format, created_at.

## 7. Delivery phases

1. Foundation: local data path, DB, audio import, health endpoint, Tauri/React shell.
2. Analysis baseline: tempo, key, chord templates, no-chord detection, segmentation, tests.
3. Timeline: waveform, player, seeking, active chord synchronization.
4. Layer separation: on-demand DSP split, cached stems, original/layered playback, per-layer mute.
5. Musical details: progression, guitar/piano voicings, alternatives/confidence.
6. Export: TXT, CSV, PDF.
7. Desktop release: sidecar startup/readiness/shutdown, FFmpeg strategy, OS-specific packaging, clean-install tests.

## 8. Acceptance criteria

- An imported supported file remains available after app restart.
- Unsupported/corrupt/oversized files fail with a clear message and do not leave orphaned files.
- Playback and chord highlighting stay synchronized within an acceptable UI tolerance.
- Clicking a chord segment seeks to its start.
- Layer separation reports progress or a clear failure, and cached stems are reused after restart.
- Switching between original and layered playback preserves the current position; muting one layer keeps the others synchronized.
- Silence is not labeled as C major or another arbitrary chord.
- Analysis shows tempo/key/progression and communicates uncertainty.
- TXT, CSV, and PDF exports contain timestamps and chord labels.
- Guitar/piano views show valid notes/voicings for supported chord symbols.
- A packaged app can start and stop the backend without requiring a manually launched terminal process.
- The app works offline and keeps all audio and metadata on the local machine.
