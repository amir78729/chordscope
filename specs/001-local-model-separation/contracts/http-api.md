# HTTP Contract: Local Separation Prototype

Planned additions to the existing loopback API. Existing track upload/detail and musical-analysis contracts are unchanged. IDs and method names are validated; no request accepts arbitrary filesystem paths, checkpoint URLs, executable names, or shell arguments.

## Method availability

`GET /separation-methods` → `200`

```json
{
  "methods": [
    {"id": "dsp", "label": "DSP estimate", "availability": "available", "reason": null},
    {"id": "htdemucs", "label": "Local model estimate (prototype)", "availability": "unavailable", "reason": {"code": "model_missing", "message": "Install local model assets using the prototype setup guide."}}
  ],
  "active_run": null
}
```

When present, `active_run` contains `run_id`, `track_id`, and `method_id`. Method records also expose `separator_version`, `sample_rate`, `max_duration_seconds` (600), and a settings summary. Availability checks never start inference or make an external request. Cache worker probes; refresh at server startup or when configured executable/asset manifest identity changes.

## Existing state endpoint, explicit method

`GET /tracks/{track_id}/stems?method=dsp|htdemucs` → `200`

Omitting `method` retains the DSP selection. Keep the existing fields; add explicit provenance and retained sets:

```json
{
  "status": "processing",
  "progress": null,
  "stage": "separating",
  "stems": [],
  "error": null,
  "error_code": null,
  "separator_version": "htdemucs-local-1",
  "sample_rate": 44100,
  "created_at": null,
  "method_id": "htdemucs",
  "run_id": "generated-uuid",
  "set_id": null,
  "provenance_verified": false,
  "available_sets": []
}
```

`status`: `unavailable | idle | processing | ready | failed`. `progress`: null or finite number in [0,1]; ready = 1. `stage`: null or `validating | decoding | separating | writing | verifying`. `error` and `error_code` are nullable sanitized strings. Unknown track = 404; unknown method = 422. For ready results, `stems` are the selected completed set; for other states they are empty and previous results appear in `available_sets`. A failed run is not hidden by a previous ready result. Opening completed sets for playback remains possible even when assets for a new run are missing.

## Start or reuse separation

`POST /tracks/{track_id}/stems?method=dsp|htdemucs`, no body

| Situation | Status | Response |
| --- | --- | --- |
| New request admitted | 202 | State with run ID; source hashing is background work |
| Duplicate active track/method | 202 | Same run ID |
| Verified completed identity found | 200, or 202 followed by ready if background hashing was needed | Ready state for that set |
| Another separation active | 409 | Structured `busy` detail with active track/method/run |
| Candidate runtime/assets missing or invalid | 503 | Structured setup error; no implicit download |
| Unknown track | 404 | `Track not found` |
| Unknown method | 422 | Validation error |
| Known duration exceeds 600 s | 422 | Structured `duration_limit` error |

No force/regenerate or arbitrary settings in this prototype. Retry a failed run by repeating the request. An adapter/settings/source identity change creates a separate set. A source-duration discrepancy found after decoding produces a failed job rather than returning a synchronous error after acknowledgement.

Structured errors retain a `detail` envelope:

```json
{"detail": {"code": "busy", "message": "Another track is being separated. Try again when it finishes.", "active_run": {"run_id": "generated-uuid", "track_id": "track-uuid", "method_id": "htdemucs"}}}
```

Frontend error parsing accepts both the current string `detail` and the new typed object. Deferred errors appear in state with codes such as `decode_failed`, `duration_limit`, `source_changed`, `out_of_memory`, `disk_full`, `worker_failed`, `interrupted`, `invalid_output`. Model setup errors use `worker_missing`, `runtime_incompatible`, `model_missing`, `model_invalid`. No raw stack traces or absolute local paths are exposed.

## Retained sets and playback

`GET /tracks/{track_id}/stem-sets` → `200 {"sets": [...]}`. Unknown track = 404.

Each set summary: `set_id` (digest or `legacy-dsp`), `method_id`, `label`, `separator_version`, `created_at`, `sample_rate`, `channels`, `frames`, `provenance_verified`, `stems`, `metrics` (nullable for legacy). `available_sets` in state uses the same summary schema. Sort newest first, leaving legacy readable. No absolute paths or asset internals are returned.

Each stem retains `id`, `label`, `file`, `url`. New URLs are `/stems/{track_id}/sets/{set_id}/{stem_id}.wav`; legacy URLs remain unchanged. New file responses validate a complete manifest, IDs, and allowlisted filename; support browser byte ranges. Replace the broad `/stems` static mount with explicit validated legacy and v2 file handlers, or ensure those handlers precede it and the fallback cannot expose unvalidated v2 files. Prefer removing the broad mount entirely while preserving legacy URL shapes. Staging and model files have no public media route.

## UI interaction contract

- Default method remains DSP; candidate selection is explicit and labeled prototype. Display method availability and setup recovery separately from playable retained results.
- Poll active status once per second while the track is mounted. Abort/ignore stale responses when track or requested method changes. Polling is status retrieval, not worker scheduling.
- Retained-set selection, generation status, and original/layers mode are separate state. A job update must not tear down the playing set. A set switch prepares a silent replacement media bank while keeping the current source audible, aligns it to the latest transport position, then commits the switch and releases old elements. Preserve play/pause state, position, original volume, and same-track mute choices by stem role. Track changes reset choices and stop every old element.
- Keep existing mute controls; add a labeled Solo control or an accessible equivalent. End/error states stop every stale element and restore original playback on failure of layer media loading or playback.
- Await the chosen stems' seek completion, readiness, and successful play promises before unmuting them. Muted original remains the WaveSurfer transport; align within 80 ms, including after seek settling. Correct on a bounded timer as well as transport events; stop corrections on pause/unmount. Use generation tokens so stale asynchronous preparation cannot activate audio after a seek, pause, track change, or newer selection. Playback errors restore the saved original volume, are visible, and do not leave a silent apparent playing state.
- Existing estimate wording becomes method-specific. Exact reconstruction language applies only to DSP, not model results. No presence/detection claim is inferred from a nonempty vocal file.
