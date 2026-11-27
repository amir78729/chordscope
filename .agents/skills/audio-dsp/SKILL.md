---
name: audio-dsp
description: Design, implement, or debug offline audio loading and DSP feature extraction in ChordScope.
---

# Audio DSP Skill

1. Read `AGENTS.md`, `memory-bank/techContext.md`, and `memory-bank/activeContext.md`.
2. Keep DSP deterministic and local. Do not add hosted inference or LLM calls.
3. Make sample rate, channel conversion, hop length, and window sizes explicit.
4. Validate empty, short, silent, clipped, and malformed audio.
5. Prefer harmonic/percussive separation only when it improves a measurable outcome; document its CPU cost.
6. Use low-frequency filtering for bass evidence. Do not call full-band chroma a bass feature.
7. Normalize feature vectors safely and avoid NaN/Inf values.
8. Keep feature extraction separate from API and persistence code.
9. Add synthetic-signal tests and small, redistributable regression fixtures where licensing permits.
10. Report CPU/memory tradeoffs and do not claim real-time performance without measurement.
