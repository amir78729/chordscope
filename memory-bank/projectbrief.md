# Project Brief

## Product
ChordScope is a local-first desktop application for single users who want to inspect the harmony of complete music recordings.

## Confirmed requirements
- Desktop app for Windows, macOS, and Linux.
- Tauri 2 shell, React + TypeScript frontend, FastAPI + Python backend.
- Import complete songs in MP3, WAV, FLAC, and M4A.
- Persistent local audio storage and SQLite metadata.
- Combined waveform, synchronized playback, and chord timeline.
- Estimate advanced chord types, including extensions and inversions/slash chords.
- Estimate BPM and musical key; show chord progression.
- Guitar and piano chord diagrams.
- Export analysis as TXT, CSV, and PDF.
- Traditional DSP only. No LLM, cloud API, account, or cloud storage.

## Product quality requirement
Display chord detections as estimates with confidence. Complete mixes can make advanced harmony ambiguous. Do not imply guaranteed transcription accuracy.

## Current implementation status
The initial scaffold includes the FastAPI upload/library/detail endpoints, local SQLite/filesystem storage, a chroma-template chord estimator, BPM/key estimation, and a React waveform/chord timeline UI. Guitar/piano diagrams, export formats, production sidecar lifecycle, and complete packaging are not yet implemented.
