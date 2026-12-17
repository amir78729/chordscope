# Data Model: Local Model-Based Separation Prototype

Status: planned design, not an implemented schema. Paths below are relative to the configured application data root. Original track and analysis records stay unchanged.

## Library Track (existing)

Keep the current SQLite track row and original file. Derive a streaming SHA-256 of source bytes for separation identity. Do not write musical analysis during separation. Capture the source hash again before publishing a result; if it changed during processing, fail that attempt.

The saved analysis is snapshotted for validation, not migrated or recalculated by this feature. Missing legacy analysis-version metadata is an existing gap; record current analysis package versions and configuration in the evaluation report rather than inventing historical provenance.

## Separation Method

An application-owned registry, not user-supplied executable configuration:

| Field | Type / rule |
| --- | --- |
| `method_id` | Allowlisted `dsp` or `htdemucs` |
| `label` | `DSP estimate` or `Local model estimate (prototype)` |
| `separator_version` | Version of the ChordScope adapter, not just model name |
| `model_identity` | Null for DSP; model name, checkpoint signature, full asset SHA-256 for the candidate |
| `settings` | Canonical settings including decode rate, segment duration, overlap, shifts, output format, channel policy, normalization policy, device, and inference thread count |
| `runtime_fingerprint` | Worker interpreter, exact dependency versions, FFmpeg version/build identity, and platform/device; current analysis environment for DSP |
| `availability` | `available` or `unavailable`, with machine-readable reason and user recovery message |

Capabilities are metadata-only checks: interpreter existence and a cached worker probe / asset manifest. Never import a model or download weights inside a status request. Missing candidate dependencies do not affect DSP availability.

## Layer Set

| Field | Type / rule |
| --- | --- |
| `schema_version` | Integer `2` |
| `set_id` | Lowercase 64-character hex SHA-256 of canonical identity |
| `track_id` | Canonical UUID of existing track |
| `source_sha256` | Full source digest |
| `method_id`, `separator_version` | Registry identity |
| `model_identity`, `settings`, `runtime_fingerprint` | Exact provenance used for generation |
| `created_at` | UTC ISO timestamp |
| `sample_rate` | Positive integer: DSP 22050; candidate 44100 |
| `channels`, `frames` | Validated channel count and decoded output frame count |
| `source_duration_seconds` | Duration measured from decoded source, not a rounded UI label |
| `shared_gain` | One finite positive gain for the entire set, preventing output clipping |
| `stems` | Named files with ID, label, file, relative URL, bytes, full SHA-256, frame count |
| `metrics` | Elapsed seconds, observed peak process-tree RSS bytes, sampling interval, output bytes; see limitations below |

Canonical identity is sorted JSON containing source digest, method/adapter version, full asset hashes, settings, and runtime fingerprint. Timestamps, output paths, and elapsed time are excluded. Changing any identity field creates a different `set_id`. Validate all filenames against the fixed stem allowlist; reject traversal, symlinks escaping the root, and invalid IDs.

Candidate sets have exactly `drums`, `bass`, `vocals`, `other`, all matching in frames/rate/channels. Mono candidate input is duplicated to stereo explicitly. DSP keeps its existing mono three-layer behavior. Outputs contain only finite samples and use one shared headroom gain; no independent stem normalization and no claim that candidate stems exactly reconstruct the mix. Candidate WAVs use 24-bit PCM; original source bytes are never rewritten.

## Separation Run

Persist private JSON journal entries, not a new SQLite schema, because this prototype adds no relational queries or multi-user scheduling.

Fields: `run_id` (generated UUID), `track_id`, `method_id`, optional calculated `set_id`, `status`, `stage`, optional `progress`, `started_at`, `updated_at`, `finished_at`, `worker_pid`, `error_code`, sanitized `error`, `metrics`, and final relative result reference. Absolute local paths and raw tracebacks are not returned to the browser.

Transitions:

```text
idle → processing(validating → decoding → separating → writing → verifying) → ready
                                      └────────────────────────────────→ failed
processing recorded before a restart → failed(interrupted)
failed → processing (new run_id on explicit retry)
```

`unavailable` is a method-capability state, not a completed or failed run. A failed candidate run can coexist with completed sets. Responses report run status separately from `available_sets`; no ready baseline may hide a candidate failure. Progress may be null when only the current stage is known. A finished journal is published atomically.

One API process supervises all runs. A global admission lock covers DSP and candidate methods, is reserved before source hashing/decoding, and is released on every terminal path. Same track/method duplicate requests share the active run; another request receives a busy response. No queue or automatic retry is introduced. Multi-worker/multiple-API separation is unsupported and documented.

## Storage and Publication

```text
audio/<track-id>.<extension>                      # existing source
stems/<track-id>/manifest.json                   # existing read-only legacy result
stems/<track-id>/{drums,bass,vocals,other}.wav    # existing files, when present
stems/<track-id>/sets/<set-id>/manifest.json      # new immutable complete result
stems/<track-id>/sets/<set-id>/*.wav
separation-jobs/<run-id>/state.json
separation-jobs/<run-id>/output/                 # unpublished staging
models/htdemucs/                                # explicitly installed local assets
models/htdemucs/asset-manifest.json
evaluations/<evaluation-id>/                    # private reports/examples
```

All staging, models, and evaluations live outside the existing `/stems` static mount. Write WAVs and manifest to staging on the same filesystem; verify expected files, hashes, durations, and samples; then atomically rename `output/` to the immutable final set directory. If the identical final set exists and validates, reuse it and discard only the current run's staging. Never call the current broad `remove_stem_files(track_id)` on a track containing completed results. Result discovery uses validated manifests, not directory presence. The public file-serving route validates set readiness before serving new set files, including range requests; incomplete data must not be served.

At startup, clean staging belonging to abandoned prototype journals, mark those runs interrupted, and preserve completed sets. On shutdown terminate the supervised child and wait for it with a short bounded timeout, then kill if necessary. A parent-pipe EOF watchdog in the worker prevents orphaned inference after abrupt parent exit. Recovery tests must verify no competing old worker remains.

### Legacy compatibility

Keep legacy manifests and URLs readable without moving or deleting files. Present them as `Legacy DSP estimate` with `provenance_verified=false`; they have no asserted source digest. They may be auditioned but are not an identity-verified cache hit for a new request. An explicit DSP request generates a v2 set if no verified current-identity result exists. Do not attach a freshly measured hash to old results as though their provenance were known.

## Evaluation Record

Private `evaluation.json` plus human-readable report and comparison pages; no proprietary audio is added to the repository.

Fields: generated `evaluation_id`, creation date, track IDs, original byte/analysis digests, frozen baseline/candidate set identities, machine/OS/CPU/RAM/runtime details, model asset provenance and license references, installation duration/bytes, per-run resource metrics and failures, nine passages, offline/synchronization/recovery results, per-criterion outcome, and owner decision.

Each passage records `track_id`, start/end seconds, which third it belongs to, audible-bass confirmation, source and clip hashes, comparison loudness measurement, finite applied gains, anonymized A/B ordering, and scores. Each rating is an integer 1–5 or explicitly `not_reviewed`; never fill missing owner ratings with inferred values. Keep the identity mapping out of the comparison page until scores have been submitted. This is a listening aid, not protection against a user deliberately inspecting local files.

Evaluation states: `prepared → scored → revealed → reviewed`. Boundaries and mappings are fixed before scoring; edits create a new evaluation revision. Missing scores make adoption criteria `pending`, not passed. A silent layer is marked silent; it must not receive unlimited gain for loudness matching. Report both observed peak RSS and its sampling interval (50 ms target); it is an observed peak and may miss shorter spikes. Do not call it an exact allocator peak.

## Canonical Field References

The following names make the prose-defined fields above addressable from implementation tasks; they do not add requirements. Entity names are the section titles (omit the parenthetical “existing” for Library Track). Table-defined fields keep their literal names. Nested names refer to attributes of the enclosing record, not new persistence entities.

- **Library Track**: `source_sha256` refers to the derived source digest; `analysis_snapshot` refers to the unchanged saved-analysis snapshot and its recorded environment metadata.
- **Separation Run**: `run_id`, `track_id`, `method_id`, `set_id`, `status`, `stage`, `progress`, `started_at`, `updated_at`, `finished_at`, `worker_pid`, `error_code`, `error`, `metrics`, `result_reference`. `set_id` is optional before identity calculation; terminal fields are absent/null until applicable; `result_reference` is relative and present only for a completed result. The public response omits private process/path details.
- **Layer Set.stems**: nested `id`, `label`, `file`, `url`, `bytes`, `sha256`, `frames` name the per-stem attributes already described above. `Layer Set.metrics` contains `elapsed_seconds`, `observed_peak_rss_bytes`, `sampling_interval_ms`, and `output_bytes`.
- **Evaluation Record**: `evaluation_id`, `created_at`, `track_ids`, `source_digests`, `analysis_digests`, `set_identities`, `machine`, `model_provenance`, `license_references`, `installation_metrics`, `run_metrics`, `failures`, `passages`, `offline_results`, `synchronization_results`, `recovery_results`, `criterion_outcomes`, `owner_decision`, and `status` name the attributes described above. `owner_decision` remains unset until owner review; `status` follows the documented evaluation transitions.
- **Evaluation Record.passages**: nested `track_id`, `start_seconds`, `end_seconds`, `third`, `bass_confirmed`, `source_sha256`, `clip_hashes`, `loudness`, `gains`, `ordering`, and `scores` name the passage attributes above. The scores follow the 1–5 / `not_reviewed` rule; ordering includes the concealed mapping, and cannot be changed after scoring begins without a new revision. Silent/unmeasurable conditions belong in `loudness` and must not trigger unbounded `gains`.
