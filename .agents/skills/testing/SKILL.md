---
name: testing
description: Add and run tests for ChordScope DSP, backend, frontend, and packaging behavior.
---

# Testing Skill

1. Read project instructions and the relevant Memory Bank context.
2. Test deterministic DSP with synthetic signals and known chord templates.
3. Test silence, short files, unsupported formats, corrupt audio, and upload size limits.
4. Test persistence across API restarts and path behavior on Windows/macOS/Linux where possible.
5. Test playback seeking, current chord highlighting, and timeline segment boundaries.
6. Avoid tests that depend on network access or copyrighted audio fixtures.
7. Run focused tests first, then the full suite.
8. Report commands and actual outcomes. Never claim an unrun test passed.
