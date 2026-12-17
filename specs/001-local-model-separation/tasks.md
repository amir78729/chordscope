---
description: "Executable tasks for the approved private local separation prototype"
---

# Tasks: Local Model-Based Separation Prototype

**Input**: Design documents from `specs/001-local-model-separation/`

**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/http-api.md](contracts/http-api.md), [contracts/worker-and-evaluation.md](contracts/worker-and-evaluation.md), [quickstart.md](quickstart.md), and `.specify/memory/constitution.md`.

**Tests**: Included because the specification explicitly requires failure, persistence, offline, repeat-analysis, and playback acceptance checks, and constitution VII requires meaningful automated verification. Write each listed behavioral test before its implementation and observe the expected failure; model-dependent tests skip explicitly until assets are installed. Never download weights in the ordinary test suite.

**Organization**: Setup → shared foundation → US1 (P1) → US2 (P1) → US3 (P2) → cross-cutting validation. All tasks start unchecked: this command generates work, it does not implement it.

## Format: `[ID] [P?] [Story] Description`

`[P]` identifies tasks that can run concurrently in the named batch after prerequisites are complete, with distinct files. Story labels map to the exact stories in the specification. An absent `[P]` means sequential by default. Dependency references in descriptions override numerical proximity; never run two edits to the same file concurrently.

## Path Conventions

All source paths are repository-relative. `data_root()/...` paths denote private runtime artifacts below the configured application data directory, never files to commit. A task may produce both source and runtime evidence; its source/evidence location is explicit. Field citations point to canonical definitions in [data-model.md](data-model.md); grouped citations apply individually to every named field.

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Establish implementation boundaries and reproducible setup without installing a model in the running analysis environment.

- [ ] T001 Record the pre-change backend package versions, current source/analysis digests, browser/OS/machine, free-disk measurement, and approved exception from plan.md in a private `data_root()/evaluations/prototype-baseline.json`; summarize commands and scope without private paths in `specs/001-local-model-separation/implementation-review.md` (canonical [data-model.md — Library Track.source_sha256 and Library Track.analysis_snapshot](data-model.md#library-track-existing)); do not change the analysis environment.
- [X] T002 [P] Create import-light package boundaries in `backend/app/separation/__init__.py` and stdlib request/event validators in `backend/app/separation/protocol.py` for the versioned JSONL contract, allowlisted method/stage/error values, bounded events, terminal-event rules, and managed request paths from `contracts/worker-and-evaluation.md`.
- [ ] T003 [P] Resolve the research.md direct pins and full dependency closure for native Python 3.11/macOS arm64 into `backend/requirements/model-worker-macos-arm64.lock`, with hashes and a reproducible setup-time `julius` wheel procedure in `backend/requirements/README.md`; document projected download/unpacked size, available Python provisioning, CPU-only selection, and package-vs-weight licensing without installing into `backend/.venv` or committing wheels.
- [X] T004 Add `psutil>=6,<8` and the opt-in `model` pytest marker to `backend/pyproject.toml`, add explicit configuration/asset skips in `backend/tests/conftest.py`, and verify any minimal backend dependency installation leaves existing numeric package versions unchanged; record the actual resolved psutil version in `specs/001-local-model-separation/implementation-review.md`.

**Checkpoint**: Protocol, installation inputs, and verification prerequisites are defined; no claimed inference success.

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Make retained-result storage and job coordination safe before either separator writes through the new service. Complete this phase before story implementation.

- [ ] T005 [P] Add synthetic/fake-output storage tests in `backend/tests/test_stem_storage.py` for identity changes, manifest validation, traversal/symlink rejection, missing/corrupt files, failed atomic publication, source changes, and unchanged legacy files; cover the canonical Layer Set fields and legacy behavior in `data-model.md` without model downloads.
- [ ] T006 [P] Add fake-worker service contract tests in `backend/tests/test_stems_api.py` for DSP-default compatibility, typed statuses, missing assets, method/UUID validation, global duplicate/busy admission, failure-vs-retained-set visibility, and byte-range serving per `contracts/http-api.md`.
- [ ] T007 Define shared internal and HTTP schemas in `backend/app/schemas.py` using canonical [data-model.md — Separation Method.method_id, Separation Method.label, Separation Method.separator_version, Separation Method.model_identity, Separation Method.settings, Separation Method.runtime_fingerprint, Separation Method.availability](data-model.md#separation-method); distinguish internal model/path details from public capability summaries and use cached metadata-only availability checks.
- [ ] T008 Define persisted/public layer-set and stem schemas in `backend/app/schemas.py` from canonical [data-model.md — Layer Set.schema_version, Layer Set.set_id, Layer Set.track_id, Layer Set.source_sha256, Layer Set.method_id, Layer Set.separator_version, Layer Set.model_identity, Layer Set.settings, Layer Set.runtime_fingerprint, Layer Set.created_at, Layer Set.sample_rate, Layer Set.channels, Layer Set.frames, Layer Set.source_duration_seconds, Layer Set.shared_gain, Layer Set.stems, Layer Set.stems.id, Layer Set.stems.label, Layer Set.stems.file, Layer Set.stems.url, Layer Set.stems.bytes, Layer Set.stems.sha256, Layer Set.stems.frames](data-model.md#layer-set); implement the separate `legacy-dsp` public summary without weakening v2 digest validation.
- [ ] T009 Define run/journal schemas and transition validation in `backend/app/schemas.py` from canonical [data-model.md — Separation Run.run_id, Separation Run.track_id, Separation Run.method_id, Separation Run.set_id, Separation Run.status, Separation Run.stage, Separation Run.progress, Separation Run.started_at, Separation Run.updated_at, Separation Run.finished_at, Separation Run.worker_pid, Separation Run.error_code, Separation Run.error, Separation Run.metrics, Separation Run.result_reference](data-model.md#separation-run); exclude private process/path fields from browser responses and keep capability unavailability separate from run failure.
- [ ] T010 Implement managed path resolution, streaming source digests, sorted canonical identity, verified set discovery, and read-only legacy projection in `backend/app/storage.py` using canonical [data-model.md — Library Track.source_sha256](data-model.md#library-track-existing) and [data-model.md — Layer Set.set_id, Layer Set.source_sha256, Layer Set.stems.file, Layer Set.stems.sha256](data-model.md#layer-set); include runtime/settings/asset identity and never assert fresh provenance for old manifests.
- [ ] T011 Implement private per-run staging, atomic journal writes, complete-output verification, final source-hash recheck, immutable set publication, and attempt-scoped cleanup in `backend/app/storage.py` according to [data-model.md — Layer Set.stems, Layer Set.shared_gain](data-model.md#layer-set) and [data-model.md — Separation Run.result_reference](data-model.md#separation-run); remove track-wide deletion from new publication/failure paths and preserve all completed sets.
- [ ] T012 Refactor `backend/app/stems.py` to use registry-backed methods, globally admitted jobs before hashing/decoding, canonical cache reuse, separate run status/available sets, background DSP execution, and guaranteed admission release using canonical [data-model.md — Separation Run.status, Separation Run.progress, Separation Run.set_id](data-model.md#separation-run); keep `backend/app/analysis/` algorithms and saved track analysis unchanged.
- [ ] T013 Implement typed method/state/start/retained-set endpoints and validated legacy/v2 WAV range responses in `backend/app/main.py` per `contracts/http-api.md`, replacing the broad stems static mount so unvalidated results cannot be served; preserve legacy URL shapes, loopback/CORS policy, and documented status codes.
- [ ] T014 Run `backend/tests/test_stem_storage.py`, `backend/tests/test_stems_api.py`, and existing `backend/tests/test_separation.py` against the new foundation, fixing only introduced regressions; record exact commands/results in `specs/001-local-model-separation/implementation-review.md` before enabling candidate writes.

**Checkpoint**: DSP operates through the retained-set foundation with fake-worker checks passing. Original audio/analysis and legacy stem bytes remain intact. Failure-safe publication is mandatory even for the first US1 demo.

## Phase 3: User Story 1 — Hear Cleaner Instrument Layers (Priority: P1) — MVP

**Goal**: Explicitly generate four local candidate layers and hear them individually or combined while preserving usable original playback.

**Independent Test**: Start separation on the reported song, obtain four complete named estimates, solo drums/bass, switch playback sources and songs, and verify offline operation and measured alignment. A formal owner-scored comparison report is not required for this story's playable demo.

### Tests for User Story 1

- [ ] T015 [P] [US1] Add asset/probe/protocol and model-adapter behavioral tests in `backend/tests/test_model_worker.py`, using mocks/synthetic signals for missing/corrupt assets, no download fallback, output finiteness/shape/gain, short/silent/mono inputs, invalid source/duration, and malformed terminal events; add separately skipped installed-worker cases per `contracts/worker-and-evaluation.md`.
- [ ] T016 [P] [US1] Add fake-media tests in `frontend/tests/stemTransport.test.mjs` for preparation readiness, rejected play, paused switching, latest-seek alignment, stale generation tokens, original-volume fallback, mute/solo semantics, and cleanup, plus an isolated controller compilation configuration in `frontend/tsconfig.transport-tests.json` and `test:transport` script in `frontend/package.json` using Node's built-in runner.

### Implementation for User Story 1

- [X] T017 [P] [US1] Implement explicit pinned asset installation and checksum/provenance validation in `backend/app/separation/assets.py` per research.md and the worker contract, including staged install, license-status disclosure, installation/free-space budget, expected safetensors class, no arbitrary checkpoints, and metadata-only verification for probe/run.
- [ ] T018 [P] [US1] Implement array/tensor-to-stems inference in `backend/app/separation/model.py` with direct verified local safetensors loading, CPU inference settings, guarded normalization/restoration, completion callbacks, source-role mapping, and shared headroom gain from canonical [data-model.md — Separation Method.settings, Separation Method.model_identity](data-model.md#separation-method) and [data-model.md — Layer Set.channels, Layer Set.frames, Layer Set.sample_rate, Layer Set.shared_gain, Layer Set.stems](data-model.md#layer-set); never import HTTP, persistence, or musical-analysis modules.
- [X] T019 [US1] Implement `probe`/`run` orchestration in `backend/app/separation/worker.py` using `protocol.py`, `assets.py`, and `model.py`: local FFmpeg decode with explicit channel policy/duration bounds, exact-frame 24-bit outputs, manifest construction, clean JSONL stdout and bounded stderr, sanitized failures, and offline flags; calculate canonical [data-model.md — Separation Method.runtime_fingerprint](data-model.md#separation-method) without altering the backend environment.
- [X] T020 [US1] Add subprocess launch/probe caching, sanitized environment/absolute interpreter configuration, dual-pipe draining, watchdogs, disk preflight, and 50 ms observed process-tree RSS supervision in `backend/app/stems.py`; implement canonical [data-model.md — Layer Set.metrics, Layer Set.metrics.elapsed_seconds, Layer Set.metrics.observed_peak_rss_bytes, Layer Set.metrics.sampling_interval_ms, Layer Set.metrics.output_bytes](data-model.md#layer-set) and [data-model.md — Separation Run.metrics](data-model.md#separation-run), terminate above the planned resource guard, and independently validate worker completion before publication (depends on T019).
- [X] T021 [US1] Install the isolated Python 3.11 worker using `backend/requirements/model-worker-macos-arm64.lock` into `data_root()/model-runtime/htdemucs-py311/`, after fresh projected-space checks; explicitly install assets with `backend/app/separation/assets.py`, run dependency/import/probe checks and the installed synthetic/30 s cases in `backend/tests/test_model_worker.py`, and record setup bytes/time and empirical compatibility in `specs/001-local-model-separation/implementation-review.md` (depends on T017–T020; no backend numeric upgrades).
- [X] T022 [P] [US1] Extend `frontend/src/types.ts` and `frontend/src/api.ts` with method capabilities, retained-set summaries, nullable progress/stages, explicit method queries, and string-or-structured errors per `contracts/http-api.md`; retain DSP as the default and make private backend fields unavailable to frontend types.
- [ ] T023 [P] [US1] Implement the pure media transition/controller in `frontend/src/lib/stemTransport.ts` and integrate `frontend/src/hooks/useStemPlayback.ts` with readiness/play confirmation, silent replacement banks, preserved transport/volume, generation tokens, all-stem drift correction, mute/solo, and visible original-audio fallback according to `contracts/http-api.md` (depends on T016 and foundation, not method-polling state).
- [X] T024 [US1] Add accessible method/retained-set selectors, generate/status/retry controls, mute/solo, and method-specific estimate copy to `frontend/src/components/StemMixer.tsx`; unavailable generation must not disable existing playable sets and reconstruction claims must remain DSP-specific (depends on T022).
- [X] T025 [US1] Integrate capability/run polling, retained-set choice separate from run state, stale-response cancellation, controller errors, and centralized play/pause/waveform-seek/finish events in `frontend/src/App.tsx`; prevent polling from recreating playing media and prevent cross-track audio (depends on T022–T024).
- [ ] T026 [US1] Run the US1 synthetic/transport/API checks and a fresh reported-song candidate run using `backend/tests/test_model_worker.py` and `frontend/tests/stemTransport.test.mjs`; verify four full-length outputs, request responsiveness, solo/mute/keyboard controls, source switching, navigation cleanup, and a fresh network-blocked reported-song run without satisfying it by cache; record SC-001/SC-005/SC-007/SC-008 observations and actual browser timing in `specs/001-local-model-separation/implementation-review.md`, keeping detailed private run evidence in `data_root()/evaluations/` (depends on T021 and T025).

**Checkpoint**: US1 delivers a playable optional local candidate, not an accepted quality replacement. DSP remains default. Any missed performance/offline/timing target is recorded as a failure, not silently waived.

## Phase 4: User Story 2 — Preserve Analysis and Recover from Problems (Priority: P1)

**Goal**: Retain originals, deterministic analysis, and completed sets across failed processing and restarts, with actionable errors.

**Independent Test**: Using synthetic isolated data roots, snapshot source/analysis/completed-set hashes, inject failures or terminate the parent, restart, and demonstrate identical preserved data, no ready partial set, no orphaned worker, released admission, and working original playback. These tests can use fake workers independently of real candidate installation.

### Tests for User Story 2

- [X] T027 [P] [US2] Add restart/journal/atomic-publication tests to `backend/tests/test_stem_storage.py` for abandoned staging, crash immediately before/after rename, corrupted journals/manifests, preserved legacy/v2 files, and identity invalidation without broad deletion per `data-model.md`.
- [X] T028 [P] [US2] Add subprocess/lifecycle fault tests in `backend/tests/test_separation_recovery.py` for missing assets, OOM/guard termination, disk errors, bad events, hung probes/runs, parent-pipe EOF, backend shutdown/restart, worker descendants, and duplicate/busy lock release; use fake workers and synthetic sources only.
- [ ] T029 [P] [US2] Add analysis isolation/integrity tests in `backend/tests/test_separation_integrity.py` that compare originals and stored analysis before/after success, failure, and restart, rerun original-input chord/key/tempo with candidate availability enabled/disabled in the same environment, and verify the backend never imports Torch; implement canonical [data-model.md — Library Track.analysis_snapshot and Library Track.source_sha256](data-model.md#library-track-existing) without rewriting saved estimates.

### Implementation for User Story 2

- [X] T030 [P] [US2] Implement restart reconciliation of interrupted journals and attempt-only staging cleanup in `backend/app/storage.py` using canonical [data-model.md — Separation Run.status, Separation Run.error_code, Separation Run.error, Separation Run.finished_at, Separation Run.result_reference](data-model.md#separation-run); reconcile already-published valid sets, preserve completed directories, and never rely on directory existence alone (depends on T027).
- [X] T031 [P] [US2] Add parent-pipe EOF watchdog and bounded worker/FFmpeg child teardown in `backend/app/separation/worker.py` with portable termination and no orphan inference after parent loss, following `contracts/worker-and-evaluation.md` (depends on T028).
- [X] T032 [US2] Implement explicit service shutdown, bounded terminate/kill/wait, journal finalization, startup reconciliation, and active-slot release in `backend/app/stems.py`, then wire FastAPI lifespan in `backend/app/main.py`; prevent PID-reuse mistakes by checking process identity and ensure single-API-process operation is documented (depends on T030–T031).
- [ ] T033 [US2] Refine persistent failure/retry visibility and retained-result selection in `frontend/src/App.tsx` and `frontend/src/components/StemMixer.tsx` so a ready older set never hides a failed new run, missing assets do not prevent cached playback, and restart restores the catalog without inference (depends on T032 and US1 frontend integration T025).
- [ ] T034 [US2] Execute `backend/tests/test_stem_storage.py`, `backend/tests/test_separation_recovery.py`, `backend/tests/test_separation_integrity.py`, and the SC-006/SC-008 failure/restart browser scenarios in quickstart.md; record exact checks and unchanged private-library source/analysis digests in `specs/001-local-model-separation/implementation-review.md` and `data_root()/evaluations/`, without modifying owner audio to inject faults (depends on T029–T033).

**Checkpoint**: Recovery is demonstrated end to end; completed sets survive and deterministic musical analysis remains unchanged. US2's backend recovery can be developed with fake workers after foundation, but integrated browser verification waits for US1.

## Phase 5: User Story 3 — Compare Quality Before Choosing a Default (Priority: P2)

**Goal**: Prepare matched anonymous listening trials and processing/resource evidence for the three library songs, then record an honest adoption decision.

**Independent Test**: Given completed baseline/candidate sets (synthetic sets suffice for tool tests), prepare nine fixed passages, render anonymous loudness-matched A/B examples, import real owner ratings, reveal identities, and produce threshold outcomes without rerunning separation. Pending ratings must remain pending.

### Tests for User Story 3

- [ ] T035 [US3] Add synthetic evaluation/command contract tests in `backend/tests/test_separation_evaluation.py` for unique valid track/set references, passage-thirds/bounds/bass confirmation, frozen revisions, finite gains/silence/true-peak handling, concealed mappings, score ranges, pending outcomes, identity reveal order, and all SC-002–SC-004 threshold boundaries per `contracts/worker-and-evaluation.md` and `data-model.md`.

### Implementation for User Story 3

- [ ] T036 [US3] Implement private evaluation schema and `prepare` command in `backend/app/separation/evaluate.py` from canonical [data-model.md — Evaluation Record.evaluation_id, Evaluation Record.created_at, Evaluation Record.track_ids, Evaluation Record.source_digests, Evaluation Record.analysis_digests, Evaluation Record.set_identities, Evaluation Record.machine, Evaluation Record.model_provenance, Evaluation Record.license_references, Evaluation Record.installation_metrics, Evaluation Record.run_metrics, Evaluation Record.failures, Evaluation Record.offline_results, Evaluation Record.synchronization_results, Evaluation Record.recovery_results, Evaluation Record.criterion_outcomes, Evaluation Record.owner_decision, Evaluation Record.status](data-model.md#evaluation-record); snapshot existing records read-only and preserve missing historical analysis provenance as unknown.
- [ ] T037 [US3] Implement passage selection/freeze/revision handling in `backend/app/separation/evaluate.py` from canonical [data-model.md — Evaluation Record.passages, Evaluation Record.passages.track_id, Evaluation Record.passages.start_seconds, Evaluation Record.passages.end_seconds, Evaluation Record.passages.third, Evaluation Record.passages.bass_confirmed, Evaluation Record.passages.source_sha256](data-model.md#evaluation-record), including all three tracks and one fixed 20 s bass-confirmed interval per third before scoring (depends on T036).
- [ ] T038 [US3] Implement `render` with identical-rate passage extraction, FFmpeg ebur128 measurement, constant-gain matching/true-peak verification, bounded silence handling, balanced anonymous A/B ordering, and private self-contained HTML/audio in `backend/app/separation/evaluate.py` from canonical [data-model.md — Evaluation Record.passages.clip_hashes, Evaluation Record.passages.loudness, Evaluation Record.passages.gains, Evaluation Record.passages.ordering](data-model.md#evaluation-record); keep the reveal map out of filenames/page data and generate no external asset dependencies (depends on T037).
- [ ] T039 [US3] Implement validated score import, save-before-reveal, worse-of-drum/vocal artifact aggregation, and all SC-001–SC-008 pass/fail/pending report outcomes in `backend/app/separation/evaluate.py` from canonical [data-model.md — Evaluation Record.passages.scores, Evaluation Record.status, Evaluation Record.criterion_outcomes, Evaluation Record.owner_decision](data-model.md#evaluation-record); never invent listening scores or conflate no voice with detected vocal absence (depends on T038).
- [ ] T040 [US3] Run `backend/tests/test_separation_evaluation.py`, then use `backend/app/separation/evaluate.py` to prepare/freeze the owner's nine passages and produce private verified DSP/candidate sets for all three songs sequentially; record full-song frame/peak checks, 5× processing target, observed RSS/storage, setup cost, failures, and runtime identity in `data_root()/evaluations/<evaluation-id>/evaluation.json` (depends on T039, US1 T026, and US2 T034; preserve all baseline sets).
- [ ] T041 [US3] Render and inspect the private comparison page using `backend/app/separation/evaluate.py`, verify 36 processed clips/nine references, measurable <=0.5 LU matching and <=−1 dBTP, and collect actual owner A/B ratings before reveal; record scores/report under `data_root()/evaluations/<evaluation-id>/` and pending owner input in `specs/001-local-model-separation/implementation-review.md` when unavailable rather than marking subjective acceptance complete (depends on T040).

**Checkpoint**: Comparison tools and evidence are usable independently of new inference. Adoption gates are passed only with actual owner scores and complete objective evidence. A failed or pending quality gate does not block delivery of the clearly labeled prototype, but it blocks claiming a successful replacement.

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Validate the complete slice, document actual behavior, and ensure the private scope remains accurate.

- [ ] T042 Verify start/middle/end and three-seek alignment, keyboard controls, media-failure fallback, responsiveness under processing, and cached-set reopening for each of the three songs in the actual browser using `frontend/src/lib/stemTransport.ts` instrumentation and quickstart.md; attach SC-005/SC-007/SC-008 measurements to `data_root()/evaluations/<evaluation-id>/evaluation.json` and summarize actual browser/platform coverage in `specs/001-local-model-separation/implementation-review.md` (depends on T040; may proceed while owner ratings T041 are pending).
- [ ] T043 Run the complete backend pytest suite, Ruff lint/format checks, frontend transport tests, TypeScript checking, and production build defined in `backend/pyproject.toml` and `frontend/package.json`; fix introduced failures, run `git diff --check`, and record exact commands/results and existing unrelated failures in `specs/001-local-model-separation/implementation-review.md` (depends on implementation T039 and fixes from T042).
- [ ] T044 Update actual setup/asset installation/startup, offline behavior, method labels/cache paths, recovery/single-process limits, disk/RAM costs, weight-license uncertainty, and measured platform coverage in `README.md`, `SPEC.md`, `memory-bank/activeContext.md`, `memory-bank/techContext.md`, `memory-bank/systemPatterns.md`, and `memory-bank/projectbrief.md`; reconcile `specs/001-local-model-separation/quickstart.md` with commands that truly exist while leaving pending quality results explicit (depends on T043).
- [ ] T045 Review `git status`, managed artifact locations, declared dependencies, and import boundaries against FR-012 and constitution I–VIII; finalize `specs/001-local-model-separation/implementation-review.md` with the scoped principle II exception, source/analysis integrity evidence, each SC-001–SC-008 result, missing owner scores/platform checks, and confirmation that no weights/audio/environments/private reports are committed and DSP remains default (depends on T044; do not mark owner listening T041 complete unless it occurred).

## Dependencies & Execution Order

### Phase Dependencies

```mermaid
flowchart TD
  S[Setup T001–T004] --> F[Foundation T005–T014]
  F --> U1[US1 T015–T026: playable prototype]
  F --> U2[US2 T027–T034: recovery and integrity]
  F --> E[US3 tooling T035–T039]
  U1 --> U2UI[US2 integrated UI/recovery verification]
  U2 --> U2UI
  U1 --> R[US3 full-song evaluation T040]
  U2UI --> R
  E --> R
  R --> L[Owner listening T041]
  R --> V[Browser coverage T042]
  V --> P[Checks/docs/review T043–T045]
  L -. actual scores or explicitly pending .-> P
```

Foundation blocks all stories. Default execution is numerical, phase by phase. Parallel work below is optional scheduling guidance, not an instruction to spawn agents automatically. The installation/runtime task never runs concurrently with another separation or environment-mutating task.

### User Story Dependencies

- **US1 (P1)**: Depends only on Setup/Foundation. This is the suggested first demonstrable slice; shared publication safety is already included. Formal quality/adoption claims wait for US3.
- **US2 (P1)**: Recovery tests/storage/watchdog can start from Foundation using fake workers; T033–T034 wait for US1's T025 browser integration and the recovery implementation. Deliver immediately after US1 before extended private evaluation.
- **US3 (P2)**: Tooling T035–T039 can be implemented with synthetic completed sets after Foundation; actual three-song runs T040 wait for US1 and US2. T041 requires the owner's genuine listening input. Continue independent checks and report pending scores if that input is unavailable.

### Within Each User Story

Write and observe meaningful failing tests before implementing covered behavior. Define models/protocols before services, services before endpoints/integration, and use fake assets until setup has passed. Implement sequential edits to shared files. The explicit `depends on` notes and parallel batches below refine the phase order; unlisted tasks follow preceding tasks in their phase. Stop model experiments on resource failure and report the failed target; do not silently change settings or delete data to force a pass.

### Parallel Opportunities

- Setup batch: T002 and T003 after T001; finish both before T004/foundation.
- Foundation test batch: T005 and T006 before schema/service changes.
- US1 test batch: T015 and T016; implementation batch T017/T018 after tests. Frontend T022 can proceed alongside backend T017–T020. T023 can proceed after its tests independently of model installation, with integration T025 joining the work.
- US2 test batch: T027/T028/T029; implementation batch T030/T031 after their tests. Do not overlap T030 storage edits with unfinished foundational storage work or T031 worker edits with unfinished US1 worker work.
- US3 tooling can proceed against fake completed sets alongside US1/US2 once Foundation is stable; its own `evaluate.py` edits are sequential. Owner listening T041 and browser measurements T042 can occur independently after T040, but coordinate writes to the private evaluation record.

## Parallel Example: User Story 1

After T014, run T015 (`backend/tests/test_model_worker.py`) and T016 (`frontend/tests/stemTransport.test.mjs`, test config/script) independently. After those tests, T017 (`assets.py`) and T018 (`model.py`) can proceed together; T022 (`types.ts`, `api.ts`) can proceed independently. Join backend results at T019–T021 and frontend results at T024–T025, then validate T026.

## Parallel Example: User Story 2

After Foundation, write T027 (`test_stem_storage.py`), T028 (`test_separation_recovery.py`), and T029 (`test_separation_integrity.py`) independently. Once US1's corresponding files are stable, implement T030 (`storage.py`) and T031 (`worker.py`) concurrently, then join at T032 lifecycle supervision and T033–T034 integration.

## Parallel Example: User Story 3

After Foundation, T035 (`test_separation_evaluation.py`) can proceed while US1 backend/frontend work continues. Then T036–T039 (`evaluate.py`) run sequentially using synthetic sets, independently of model installs. After T040, owner listening T041 and browser measurement T042 are independent activities; serialize their final `evaluation.json` updates to avoid lost evidence.

## Implementation Strategy

### MVP First (User Story 1)

Complete T001–T014, then T015–T026. Demonstrate the reported song's four candidate layers with original playback fallback and no changes to analysis. This is a labeled experiment; do not claim cleaner isolation without owner listening. Foundation safety cannot be deferred from the MVP.

### Incremental Delivery

Deliver US1 as the playable optional candidate; add proven crash/restart/integrity handling with US2; add comparison tooling and three-song evidence with US3. Run focused checks at each checkpoint. Continue independent work when owner scoring is pending, preserving the distinction between implementation complete and quality acceptance passed. Default separation remains DSP throughout this invocation's scope.

### Parallel Team Strategy

After shared models/contracts stabilize, separate owners may handle worker/backend, playback/frontend, and private evaluation tooling in distinct files. Keep `storage.py`, `stems.py`, `main.py`, and review/evaluation artifacts single-writer during overlapping work. Platform-specific locks and release packaging are follow-up work, not extra tasks in this slice.

## Notes

All 45 tasks use sequential IDs and explicit source or managed-evidence paths. Phase 1/2/6 tasks have no story label; Phase 3/4/5 tasks require US1/US2/US3 respectively. All field constraints—including prose-defined nested evaluation fields—have implementing-task citations to their canonical `Entity.field` in data-model.md. Stable field aliases are documented there solely for traceability.

Coverage: FR-001/FR-004/FR-005 → foundation + US1; FR-002 → US1 offline/asset checks; FR-003/FR-006/FR-007/FR-008 → foundation + US2; FR-009/FR-010 → US3; FR-011 → US1 copy + US3 reports; FR-012 → setup/private artifact policy + final review. SC-001/SC-005/SC-007/SC-008 → T026/T040/T042; SC-006 → T029/T034; SC-002/SC-003/SC-004 → T035/T039/T041. Exact thresholds remain canonical in spec.md rather than being duplicated into task-specific alternatives.

Generation validation (2026-12-01): automated document checks passed for all 45 sequential unchecked task IDs, file paths, phase/story labels, and 82 canonical field citations with resolving data-model anchors. Counts: 18 shared tasks, 12 US1, 8 US2, 7 US3; 15 tasks carry conditional parallel markers. Feature Markdown whitespace checks and `git diff --check` passed. No `.specify/extensions.yml` exists at the pre/post checks, so no hooks were registered to execute. No implementation, installation, inference, or application tests were performed by task generation.
