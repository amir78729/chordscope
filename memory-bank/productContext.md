# Product Context

## User and use case
A single user runs ChordScope locally, imports a complete song, and explores where estimated chords occur in the recording.

## Core workflow
1. Import a supported audio file.
2. Persist the original file locally.
3. Analyze harmony, tempo, and key.
4. Browse the waveform and chord blocks.
5. Play, pause, seek, and click a chord to jump to its start.
6. Wait for automatic local instrument-layer preparation. Playback defaults to
   Layers; switch to the original mix if desired, or adjust/mute individual layers.
7. Review progression and voicing diagrams.
8. Export the analysis.

## Trust and UX
- Make local-only storage visible in the interface.
- Show analysis uncertainty; confidence is a heuristic, not a calibrated probability.
- Present separated layers as DSP estimates with bleed between parts; never imply studio-grade stems.
- AI layers (optional local HTDemucs) show per-layer heuristic confidence from
  loudness and frequency range; instruments without evidence are omitted.
- Preserve the source audio unchanged.
- Layer preparation is required for playback. Failed imports retain their local
  song for retry; no automatic fallback to original-only playback. Existing songs
  without layers are prepared when opened. Imports support up to 30 minutes/500 MB.
- Do not send audio to external services.
