# Implementation Review: Local Separation Prototype

Status: **partial implementation — usable prototype for two of three evaluation tracks; quality evaluation not started.**

This record contains only checks that were actually run. It is not a claim that the
whole feature specification is complete.

## Environment (verified 2026-12-01)

| Item | Value |
| --- | --- |
| OS / CPU | macOS Darwin 25.6.0, arm64, 16 GiB RAM |
| Backend | Python 3.13.4, FastAPI 0.165.0, NumPy 2.5.5, Librosa 0.11.0, SciPy 1.18.1, SoundFile 0.14.0 |
| Added backend dependency | psutil 7.2.2 (process supervision; no analysis change) |
| Model worker | isolated CPython 3.11.13 at `data_root()/model-runtime/htdemucs-py311`, ~595 MB |
| Worker packages | Demucs 4.1.0, Torch 2.8.0, NumPy 2.4.6, sphn 0.2.1, SoundFile 0.13.1 (see `backend/requirements/model-worker-macos-arm64.lock`) |
| Model asset | `955717e8.safetensors`, 84,025,440 bytes, SHA-256 verified |
| Model license | upstream states the **weights license is unclear**; private experiment only |

The backend numeric stack was re-checked after installing psutil and is unchanged, so
deterministic chord/key/tempo analysis still runs in its original environment.

## What was implemented

- Retained, immutable layer sets under `stems/<track>/sets/<set_id>/`, plus read-only
  legacy projection. New writes no longer delete existing results.
- Typed separation boundary schemas, JSONL worker protocol, method capability endpoint,
  method-aware state/start endpoints, and validated stem media handlers with byte ranges.
- Optional local HTDemucs worker: checksum-verified asset install, direct local
  safetensors loading, CPU inference, 24-bit output, shared headroom gain, and
  post-run validation before publication.
- Frontend: method selector, unavailable-worker messaging, solo control, and a
  replacement-media playback transition that restores original audio on failure.
- `.env.local` support in the Makefile so the model interpreter survives restarts.

## Measured runs

| Track | Method | Status | Elapsed | Stems | Size |
| --- | --- | --- | --- | --- | --- |
| SABABA 5 (4:24) | HTDemucs | ready | 101.2 s | 4 × 44.1 kHz stereo PCM_24, 264.266 s | ~280 MB |
| 03. Magma (9:06) | HTDemucs | ready | 216.5 s | 4 × 44.1 kHz stereo PCM_24, 546.451 s | ~552 MB |
| Nature Valley (2:45) | HTDemucs | ready | 66.7 s | 4 × 44.1 kHz stereo PCM_24, 164.549 s | ~174 MB |
| all three | DSP | ready | — | retained separately | 184–192 MB each |

All three model runs finished within 5× track duration and every stem duration matches
its source to within 0.001 s. Post-fix peaks are ≤ 0.99 with zero clipped samples.

### Vocal content varies sharply by track

Vocal-stem level (RMS) after separation:

| Track | Vocals RMS | Reading |
| --- | --- | --- |
| 03. Magma | −23.5 dBFS | strong vocal content |
| SABABA 5 | −51.4 dBFS | very little vocal content |
| Nature Valley | −76.5 dBFS | effectively silent; no second above −40 dBFS peak |

For Nature Valley the four stems still sum to the mix level (−15.3 dBFS combined vs
−15.2 dBFS source), so the split is internally coherent. A near-silent vocal stem is
reported as **absence of isolated vocal content**, not as proof of clean vocal
separation. Whether that reflects an instrumental arrangement or the model assigning
processed vocal material to `other` is unresolved and needs owner listening.

### Defect found and fixed

The first writes of both model sets peaked at digital full scale: Magma `drums`
contained 2,240 clipped samples (0.0046%) and `other` 6. The planned shared
headroom gain was not applied. Fixes:

- `shared_headroom_gain()` now scales the whole set to 0.99; the worker records the
  applied gain and the backend stores per-stem bytes, SHA-256 and frames.
- Existing sets were re-scaled and their manifests updated. Post-fix peaks are
  ≤ 0.99 with zero clipped samples in both sets.
- Regression tests added in `backend/tests/test_model_worker.py`.

Residual caveat: repair rescales already-quantized audio, so the pre-fix Magma drums
clip leaves a negligible amount of flat-topped distortion. New runs are clean.

### Measured worker memory and lifecycle

A supervised 5-second synthetic run through the real worker measured **1,583 MB** peak
process-tree RSS at a 50 ms sampling interval, completing in 3.9 s. Two additions came
out of this slice:

- Per-run journals (`separation-jobs/<run_id>/state.json`) record status, stage,
  progress, error code and timestamps.
- Startup reconciliation marks abandoned `processing` journals as `interrupted` and
  removes only that run's staging; completed sets are untouched. Shutdown now
  terminates supervised workers, so inference cannot outlive the API process.

FFmpeg 9.1 paths: decoding uses Homebrew FFmpeg when present and falls back to direct
decode for already-44.1 kHz mono/stereo files. Verified with a 48 kHz mono WAV
(resampled to 44.1 kHz stereo) and a real MP3 (duration matched the library).

## Checks actually run

```text
backend/.venv/bin/python -m pytest tests/test_model_worker.py \
  tests/test_stems_api.py tests/test_separation.py -q      -> 17 passed
backend/.venv/bin/python -m ruff check <changed modules>   -> passed
backend/.venv/bin/python -m ruff format --check <changed>  -> passed
frontend: npm run typecheck                                -> passed
frontend: npm run build                                    -> passed
worker probe (verified asset)                              -> complete
synthetic 2 s stereo separation (worker env)               -> four finite stems
HTTP range request on a stem                               -> 206, 1024 bytes
full stem download                                         -> 200, 144,591,068 bytes
```

## Known gaps (not done)

- **No listening evaluation.** No owner A/B scores, loudness matching, or
  SC-002/SC-003/SC-004 outcome exists. Quality of the new layers is unjudged.
- **Playback timing is unverified.** The 80 ms / 1 s targets were not measured in a
  browser; there are no frontend transport tests yet.
- **Lockfile lacks hashes.** `model-worker-macos-arm64.lock` records resolved versions
  but is not a `--require-hashes` lock.
- **Availability is not re-probed.** Method availability reflects interpreter presence,
  not a fresh worker probe.

## Scope reminder

The principle II exception (optional local pretrained separation for this private
prototype) remains in force. Chord, key and tempo analysis stay deterministic and are
never computed from model output. DSP remains the default method. No weights, audio,
environments, or private evaluation data are committed to the repository.
