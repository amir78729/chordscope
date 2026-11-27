---
name: chord-recognition
description: Implement and evaluate chord templates, chord segmentation, inversions, extensions, and confidence handling.
---

# Chord Recognition Skill

1. Read the project instructions and Memory Bank before changing the recognizer.
2. Treat labels as hypotheses. Confidence is a ranking score unless calibrated against labeled data.
3. Maintain explicit interval templates and document enharmonic spelling policy.
4. Penalize unnecessary complexity so noisy frames do not over-predict extensions.
5. Use a separate low-frequency feature for bass-note/inversion evidence.
6. Include a no-chord/silence state; do not force every frame into a chord.
7. Smooth labels without erasing short legitimate passing chords. Make thresholds configurable and test edge cases.
8. Preserve timestamps in seconds and define segment boundary semantics clearly.
9. Evaluate major/minor, seventh, suspended, extended, and inversion cases separately.
10. Do not claim advanced full-mix accuracy without a representative, licensed evaluation set.
