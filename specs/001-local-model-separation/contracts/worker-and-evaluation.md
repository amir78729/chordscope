# Worker and Evaluation Contracts

These are planned local interfaces; the commands and modules do not exist yet. They are not network services.

## Model-worker process

The API launches an allowlisted, configured worker Python with `subprocess.Popen` argument lists and `shell=False`. Configuration is administrator/developer environment state, never a browser request. `CHORDSCOPE_MODEL_PYTHON` points to the isolated interpreter; an unset/missing executable disables the candidate only. Worker code is under `backend/app/separation/`, which must not import FastAPI, SQLite, or the musical-analysis pipeline.

Proposed invocations:

```text
<model-python> -m app.separation.worker probe --data-root <managed-root>
<model-python> -m app.separation.worker run --request <managed-job-request.json>
<model-python> -m app.separation.assets install --model htdemucs --data-root <managed-root>
```

Set working directory / module search path explicitly to `backend/` so the source worker is importable without installing the analysis package into its environment. Restrict native compute threads to four by default (and at least one core fewer than the machine's logical CPU count when fewer than five are available). Resolve all paths through managed-root validation.

`install` is the only command permitted to download weights; it reports origin, license status, expected checksum, bytes, and observed full SHA-256, and writes the asset manifest only after validation. `probe` and `run` use `demucs.hf.load_safetensors_model` on the verified local asset, fail on absent/corrupt assets, and have no download fallback. Do not use `get_model`, the stock CLI, or a local legacy checkpoint repository: they either permit network loading or do not load these safetensors. Validate the expected metadata class `demucs.htdemucs.HTDemucs` before loading. Uploaded checkpoints are never accepted. Set `HF_HUB_OFFLINE=1` and `HF_HUB_DISABLE_TELEMETRY=1` for the worker; verify network independence separately.

Request schema, version `1`: `run_id`, `track_id`, source path and expected digest, managed staging directory, method ID, adapter version, model manifest path, and canonical settings. All are produced by the service; the worker revalidates the managed path boundaries. The request never includes analysis or permission to write original files. The parent keeps stdin open; EOF triggers the worker's parent-loss watchdog. EOF is not used as normal successful-run completion.

One compact JSON object per stdout line, UTF-8, max 64 KiB per event; diagnostics go to bounded stderr/local log. No tqdm or library messages may corrupt stdout. Events:

```json
{"v":1,"event":"stage","run_id":"generated-uuid","stage":"decoding","progress":null}
{"v":1,"event":"progress","run_id":"generated-uuid","stage":"separating","progress":0.4}
{"v":1,"event":"complete","run_id":"generated-uuid","manifest":"output/manifest.json"}
```

Failure event: `v`, `event="error"`, `run_id`, allowlisted `code`, sanitized `message`; nonzero exit. Progress is monotonic within the whole run, and unknown progress stays null. Exactly one terminal event; zero exit without a valid complete event is a failure. The parent validates the manifest/files independently before atomic publication. A worker cannot select a final publication path.

Use the model's chunk callback if supported by the pinned runtime; otherwise emit a stage and periodic heartbeat without fabricated percentage. The parent samples process-tree RSS every 50 ms, drains both output pipes, records elapsed monotonic time and final output bytes, and bounds retained logs. Exit, malformed output, EOF, startup/probe timeout, and resource exhaustion must all release admission and preserve completed sets. Planned probe timeout: 30 s; planned run watchdog: max(120 s, 10 × decoded duration), which is a recovery bound, not a passing performance target. A slower-than-5× run already misses SC-005 even if it completes before the watchdog.

## Private evaluation command

Run with the normal backend interpreter, without importing Torch:

```text
python -m app.separation.evaluate prepare --track-ids <three-uuids>
python -m app.separation.evaluate passages --evaluation <uuid> --track <uuid> --starts <s1> <s2> <s3> --confirm-bass
python -m app.separation.evaluate render --evaluation <uuid>
python -m app.separation.evaluate report --evaluation <uuid> --scores <local-score-json>
```

`prepare` snapshots original/analysis digests and creates a private evaluation draft with no audio copied into the repository. `passages` validates exactly one 20 s bass-containing segment per track third and freezes the nine intervals before scoring. `render` requires completed baseline/candidate sets and creates a self-contained offline HTML listening page and local clips under `evaluations/<uuid>/`; no external fonts/scripts. `report` validates scores before revealing the A/B mapping and calculates SC-002–SC-004. Missing ratings remain pending; subjective ratings cannot be supplied by an automatic quality guess.

The page provides anonymous A/B examples for solo drums and solo vocals at identical passage positions, plus an original reference. Render listening copies at the same sample rate without concealing the DSP baseline's bandwidth limit. Compute integrated loudness and true peak with FFmpeg's `ebur128`. Use a single linear gain per example; if either version would exceed −1 dBTP, attenuate the whole A/B pair by the same extra amount. Verify a loudness difference of at most 0.5 LU for measurable pairs. Do not peak-normalize each file as a substitute for loudness matching. For silent or unmeasurably quiet clips, skip amplification, label the measurement condition in the report, and require owner review; never divide by zero. Log loudness, peaks, gains, and target mismatches. Missing voice/detail must be noted rather than treating an empty vocal estimate as proof of good separation.

Score schema: `evaluation_id`, passage ID, concealed label (`A`/`B`), integer scores for drum leakage, bass leakage into vocals, drum detail, and separate drum/vocal freedom-from-artifact scores, plus optional comment. The worse of the two artifact ratings is used for SC-004. All nine passages must be scored for both methods before declaring listening acceptance passed. Randomize trial order, balance A/B method assignment 4/5 across passages, and save ratings before revealing identities. Machine/setup metrics and failure records are attached separately from subjective ratings.

The local comparison workflow is a lightweight evaluation aid, not a new public application route or a general export feature. Reports and audio examples stay in the application data directory. Share only redacted numerical summaries when requested; model weights and copyrighted tracks are never committed.
