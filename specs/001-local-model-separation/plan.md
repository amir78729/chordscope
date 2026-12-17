# Implementation Plan: Local Model-Based Separation Prototype

**Branch**: `main` (actual Git branch) | **Date**: 2026-12-01 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/001-local-model-separation/spec.md`

**Feature identifier**: `001-local-model-separation`. The setup script reports this identifier in its `BRANCH` field by falling back to the feature directory name; `git branch --show-current` confirms `main`. No branch was created or switched.

**Status**: Phase 0 research and Phase 1 design complete. Implementation, dependency installation, inference, and acceptance evaluation have not run.

## Summary

Add an optional local HTDemucs separator to the existing browser application, preserving the current DSP separator and unchanged deterministic chord/key/tempo analysis of the original audio. Run the model in an isolated Python 3.11 CPU subprocess, explicitly install and checksum-pin an 84 MB safetensors model, and retain immutable method-specific results. Reuse the current layer mixer with robust media preparation/failure handling. Compare the three private library songs through nine fixed, anonymous loudness-matched A/B trials and resource measurements before any default change.

## Technical Context

**Language/Version**: Existing backend Python >=3.11 (local interpreter 3.13.4); isolated candidate worker CPython 3.11.16; frontend strict TypeScript ~5.6.2 and React 19. Existing analysis numeric dependencies are preserved.

**Primary Dependencies**: Existing FastAPI, Pydantic, Librosa, NumPy, SciPy, SoundFile, React Router, WaveSurfer 7, shadcn/ui, and FFmpeg. Candidate worker: Demucs 4.1.0, Torch 2.8.0 CPU, NumPy 2.2.6, sphn 0.2.1, safetensors 0.6.2, SoundFile 0.13.1 and the direct pins in [research.md](research.md). Backend adds psutil >=6,<8 for portable process-tree RSS/termination. Resolve and hash-lock the actual worker closure before installation; starting pins are source-checked, not install-verified.

**Storage**: Existing track SQLite table is unchanged. Versioned completed layer sets, private staging/journals, model assets, worker environment, and evaluations live under central `data_root()`. Source bytes and saved analysis are read-only to separation. Legacy stem files remain readable in place.

**Testing**: Pytest backend tests with synthetic audio and fake subprocesses; opt-in installed-model smoke tests; Node built-in runner against extracted pure media-transition logic plus actual-browser playback checks; Ruff lint/format, TypeScript checking, production build. Real song quality is assessed locally by the owner, not automated tests or the agent claiming to have listened.

**Target Platform**: First verified target during implementation: current macOS arm64, Darwin 25.6.0, 16 GiB RAM, local browser. CPU subprocess/path design preserves Windows and Linux portability. Windows/Linux smoke testing, Intel Mac and other architecture-specific locks are not yet verified. Tauri packaging and acceleration are outside scope.

**Project Type**: Local single-user web app with a Python HTTP service, independent DSP pipeline, and optional supervised model worker. No accounts, external inference service, or new server process listening on a port.

**Performance Goals**: Acknowledge and navigate within 2 s excluding initial media load; full songs separate within 5× duration; cached results reopen within 2 s excluding buffering; stem/clock error <=80 ms and recovery within 1 s after seek/buffering settles. Four complete candidate stems within 50 ms source duration. Record observed peak RSS, elapsed time, storage, and setup cost. These are acceptance targets, not measurements already achieved.

**Constraints**: Offline after explicit setup, no audio upload, one separation globally, max 600 s, no partial result exposure, no broad cleanup of retained sets, deterministic musical analysis unchanged. Start with four compute threads and 6 GiB observed-RSS worker guard on this 16 GiB machine. Disk budget is checked before setup/runs; ~7.6 GiB free was observed during planning. Weights license is unclear upstream; private experiment only, no redistribution/commercial-release claim. All layers are estimates.

**Scale/Scope**: Three existing tracks (~2:45, 4:24, 9:06); one single-process API and one active job; nine 20 s listening passages. No automatic import separation, general export feature, GPU selection, cancellation UI, queues, model training, public evaluation corpus, or production installers.

## Constitution Check

Pre-research gate: PASS with the explicit, bounded principle II exception below. Post-design gate: PASS for this planned local prototype with the same exception. Execution acceptance is not implied by design compliance.

| Principle | Design and required verification | Pre / post design |
| --- | --- | --- |
| I — Local operation/privacy | Explicit asset installation only; verified local loader; private staging/evaluations; loopback/CORS unchanged. Prove a blocked-external-network separation and playback. | Pass / Pass |
| II — Deterministic analysis/honest estimates | DSP chord/key/BPM continue on original in unchanged numeric environment; compare byte/analysis digests and repeat analysis. Model separation alone uses the approved exception. Copy and reports disclose leakage/artifacts and leave owner scores pending. | Approved exception / Approved exception |
| III — Architecture/types | HTTP schemas/validation in boundary modules, jobs in service, paths/publication in storage, tensor inference in standalone worker adapter. Lazy optional imports, typed frontend models, no Torch in API process. | Pass / Pass |
| IV — Durable data/imports | No source writes; validated UUIDs/methods/hashes/paths; private staging, atomic completed sets, legacy read compatibility, scoped failed-attempt cleanup. Test corruption, disk failure, restart, and unknown IDs. | Pass / Pass |
| V — Responsive/accessibility/sync | One admitted job supervised outside request handling, visible stages/errors, original fallback, labeled keyboard controls, media-generation tokens. Verify actual browser 80 ms/1 s timing and busy behavior. | Pass / Pass |
| VI — Current web/future portability | Browser prototype only; no dependency on Tauri completion. Portable subprocess and psutil interfaces; report macOS/browser validation and untested platforms accurately. | Pass / Pass |
| VII — Evidence-based checks | Synthetic/fake-worker tests offline; actual installed-model smoke and private song runs separately; lint/type/build; quantitative and owner-scored acceptance report. No audio, weights, environments, or generated reports in Git. | Pass / Pass |
| VIII — Small/documented delivery | Deliver storage/recovery, worker, interface, and evaluation as reviewable slices. Update README/SPEC/Memory Bank as behavior lands. No implementation status inflation. | Pass / Pass |

### Recorded exception and scope reconciliation

- **Affected rule**: Constitution II requires deterministic DSP separation and explicit approval for pretrained separation; repository AGENTS.md also requires owner approval for pretrained inference.
- **Approval**: On 2026-12-01, after discussing a local pretrained separator with independent deterministic musical analysis, the owner instructed: “lets start with a local prototype on your machine using your example songs.” The follow-up specification and this planning request preserve that authorization.
- **Scope**: Optional pretrained separation in this private local prototype only. No hosted inference, LLM, learned chord/key/BPM analysis, default replacement, or distributed release is authorized.
- **Rationale**: Existing HPSS/low-pass/center rules demonstrably mix bass harmonics with vocals and cannot reliably distinguish instrument identity in overlapping audio.
- **Consequences**: Separate runtime and model storage, greater compute/memory use, imperfect estimated layers, possible platform variation, and an unresolved upstream weights license for future distribution. No exact reconstruction promise for model results.
- **Review obligation**: Carry this exception and actual validation evidence into implementation review. This is not a permanent constitutional amendment. SPEC.md and Memory Bank scope wording are reconciled during planning; README implementation wording changes only when behavior is delivered.

## Project Structure

### Documentation (this feature)

```text
specs/001-local-model-separation/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── http-api.md
│   └── worker-and-evaluation.md
└── checklists/requirements.md
```

`tasks.md` is produced by `/speckit.tasks`, not this planning command. Runtime reports and copyrighted listening examples belong in the app data directory.

### Source Code (repository root)

```text
backend/
├── pyproject.toml                    # existing backend + psutil; no model dependencies
├── requirements/
│   └── model-worker-macos-arm64.lock # proposed hash-locked isolated runtime
├── app/
│   ├── main.py                      # typed method/status/start/list/media endpoints
│   ├── schemas.py                   # proposed separation boundary schemas
│   ├── storage.py                   # identity, journals, staged publication, legacy reads
│   ├── stems.py                     # global admission and subprocess supervision
│   ├── analysis/                    # original deterministic pipeline unchanged
│   └── separation/                  # proposed; no HTTP/persistence imports in DSP adapter
│       ├── __init__.py
│       ├── protocol.py              # stdlib worker request/event definitions
│       ├── assets.py                # explicit install and verification
│       ├── worker.py                # probe/run, local decode/output, JSONL
│       ├── model.py                 # array/tensor-to-stems; model loading/inference
│       └── evaluate.py              # private A/B prep and report, no Torch import
└── tests/
    ├── test_separation.py           # existing DSP regression
    ├── test_stems_api.py            # compatibility, method identity, busy/failure behavior
    ├── test_stem_storage.py         # proposed atomicity/restart/legacy coverage
    ├── test_model_worker.py         # proposed protocol and opt-in real model smoke
    └── test_separation_evaluation.py # proposed passage/gain/scoring validation
frontend/
├── src/
│   ├── api.ts
│   ├── types.ts
│   ├── App.tsx
│   ├── components/StemMixer.tsx
│   ├── hooks/useStemPlayback.ts
│   └── lib/stemTransport.ts         # proposed pure media transition/controller logic
└── tests/stemTransport.test.mjs     # proposed Node built-in tests against compiled controller
README.md
SPEC.md
memory-bank/
```

**Structure Decision**: Extend existing modules rather than introducing a second app or a general plugin system. Keep the approved DSP pipeline unchanged; its existing adapter can run through the same globally admitted service. Worker inference has its own interpreter and never imports FastAPI or storage. The normal interpreter can run evaluation without Torch. Model assets and environments are managed local data, not repository source or package data.

## Phase 0 — Research Decisions

Completed in [research.md](research.md): candidate/version, license distinction, isolated dependency tuple, exact weights identity, offline loading, segmentation/resource budget, durable cache/job design, playback transitions, and owner evaluation protocol. No design clarification remains. Compatibility, memory, sound quality, and timing are hypotheses with named execution checks, not unresolved design decisions.

## Phase 1 — Design and Delivery Sequence

1. **Preserve and identify results**: Add typed models, canonical cache identity, immutable v2 sets, private staging, legacy read compatibility, journals/recovery, and one global admission lock. Start with fake worker output and existing DSP tests. Remove track-wide destructive cleanup from failure/write paths. Keep URLs for legacy files stable.
2. **Prepare the candidate runtime**: Resolve hash-locked arm64 Python 3.11 worker dependencies without modifying the running backend numeric environment. Check disk requirements and maintain the reserve. Add explicit asset install/probe and verify pinned hashes. CPU-only baseline; no runtime network fallback.
3. **Run model jobs**: Implement fixed-setting local adapter and JSONL worker, source validation, silence/short/mono cases, model input normalization, overlap inference, shared-gain 24-bit output, progress, observed-RSS guard, timeout and parent-loss recovery. Benchmark a 30 s smoke input before the full reported song; then the other two songs. Report failures rather than silently changing the tested configuration.
4. **Expose usable playback**: Add method and retained-set choices, preserve original/layered mode, solo/mute accessibility, robust silent-bank preparation/commit/fallback, and stale-operation cleanup. Run fake-media tests and actual browser checks, including waveform seeks and failed media loads. Current WaveSurfer remains master clock.
5. **Evaluate and document**: Freeze the nine original-only passages, prepare private anonymous loudness-matched clips, obtain actual owner scores, attach offline/analysis-integrity/recovery/sync/resource evidence, and decide each success criterion. Pending owner listening is explicitly pending. Update operational documentation with actual setup/run commands, known limitations, and tested platforms. Keep DSP as default regardless of incomplete evaluation.

Contracts: [HTTP/UI](contracts/http-api.md), [worker/evaluation](contracts/worker-and-evaluation.md). Persistence: [data-model.md](data-model.md). Execution scenarios: [quickstart.md](quickstart.md).

### Verification and traceability

| Requirements / outcomes | Evidence required during implementation |
| --- | --- |
| FR-001, FR-004, FR-008; SC-001, SC-005 | Typed endpoint tests, duplicate/busy tests, progress/failure tests, 30 s smoke and all three full-track duration/runtime/resource reports |
| FR-002; SC-007 | Verified asset hashes, local-only loader tests, blocked external network run, local media playback and cache reuse |
| FR-003; SC-006 | Before/after source and analysis digests; repeated original-input analysis in unchanged environment with candidate enabled/disabled |
| FR-005; SC-008 | Controller rejection/stale-operation tests, keyboard checks, actual start/middle/end/three-seek drift measurements per song |
| FR-006–FR-007 | Legacy files unchanged; source/model/settings/runtime cache invalidation; partial publication, corrupt manifest, shutdown/restart, memory/storage failure tests |
| FR-009–FR-011; SC-002–SC-004 | Nine frozen matched passages, loudness/true-peak logs, concealed label mapping, owner ratings, threshold report with failures and pending states |
| FR-012 | Repository/status and artifact-location review; only synthetic/permitted fixtures in automated tests |

Run focused tests first, then full backend tests and Ruff checks, then frontend typecheck/build and transport tests. The quickstart distinguishes existing commands from planned additions. No implementation tests, imports, installs, or model runs were executed in this planning phase. Only source/docs/environment inspection and documentation validation ran.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
| --- | --- | --- |
| Constitution II deterministic-DSP-only separation: approved prototype exception | Learned instrument patterns address the observed leakage/classification failure | Pure frequency/center rules cannot reliably identify overlapping instruments; DSP remains the default and musical-analysis implementation |

The subprocess and immutable cache are directly required by dependency isolation and retained-result/recovery requirements; no additional architectural exception is introduced.

## Planning Validation Record

- Ran `.specify/scripts/bash/setup-plan.sh --json`: resolved the existing feature and composed the plan template successfully. Its `BRANCH` value is the feature identifier; separately verified actual Git branch `main`.
- Ran read-only local environment/package inspection: macOS arm64, 16 GiB RAM, existing backend Python 3.13.4; Torch absent. Disk inspection reported about 7.6 GiB free at that time.
- Reviewed official Demucs 4.1.0 package/source, local loader and inference callbacks, pinned model metadata, current upstream license statement, WaveSurfer source, and FastAPI heavy-work guidance (including Context7 public documentation retrieval).
- Ran a documentation validation script: all six design artifacts exist, required plan sections are present, relative links resolve, no unresolved design placeholders remain, and `tasks.md` was not generated. Passed.
- Ran `git diff --check`: passed. Additional new-file whitespace/marker checks are part of the final document review.
- Checked `.specify/extensions.yml` before and after planning: absent; no pre/post hooks registered to run.
- No dependency installation, model download, inference, application test, frontend build, or subjective listening evaluation ran. Their status remains pending implementation.
