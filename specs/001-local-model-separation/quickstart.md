# Quickstart Validation: Local Separation Prototype

This is the planned end-to-end validation guide. Commands for `app.separation.*`, the worker lockfile, the `model` pytest marker, and the frontend transport-test script are implementation deliverables and do not exist yet. Do not interpret this guide as evidence that the prototype is installed or passing. Run each step after the corresponding implementation is complete. Contracts and schemas: [HTTP/UI](contracts/http-api.md), [worker/evaluation](contracts/worker-and-evaluation.md), [storage](data-model.md).

## 1. Prerequisites and preserve the current environment

- Existing backend/frontend can start using README instructions; the app is currently at `http://localhost:5173/`.
- Native arm64 Python 3.11 (planned pin 3.11.16), FFmpeg on PATH, Node >=20, and the existing Python 3.13 backend environment.
- The three owner tracks listed in the specification are present. Do not copy their audio into source directories or tests.
- Check free space before installation. Planning observed ~7.6 GiB free, which must be checked again against resolved environment/download sizes. Keep at least 3 GiB free after setup; do not delete user files to meet the budget.
- Record the current backend `pip freeze`, source byte digests, and exact saved analysis before testing. The private evaluation command below supplies the latter snapshots. No separation code may write originals or analysis.
- Demucs code is MIT; upstream says weights licensing is unclear. This guide is for the approved private experiment, not permission to redistribute weights or a commercial release.

From the repository root, existing inspection commands:

```bash
backend/.venv/bin/python --version
backend/.venv/bin/python -m pip freeze
ffmpeg -version
curl --fail http://127.0.0.1:8765/tracks
```

Use the central data path. Example for the initial macOS machine (a preexisting `CHORDSCOPE_DATA_DIR` override must be retained):

```bash
export CHORDSCOPE_DATA_DIR="${CHORDSCOPE_DATA_DIR:-$HOME/Library/Application Support/ChordScope}"
export CHORDSCOPE_MODEL_PYTHON="$CHORDSCOPE_DATA_DIR/model-runtime/htdemucs-py311/bin/python"
```

Do not install model dependencies in `backend/.venv`. On Windows use the isolated environment's `Scripts/python.exe`; select a platform-specific CPU lock rather than reusing the macOS one. Windows/Linux validation remains a later execution check.

## 2. Install the isolated worker and assets (planned commands)

After the full macOS arm64 lock is resolved and disk space validated:

```bash
python3.11 -m venv "$CHORDSCOPE_DATA_DIR/model-runtime/htdemucs-py311"
"$CHORDSCOPE_MODEL_PYTHON" -m pip install --require-hashes -r backend/requirements/model-worker-macos-arm64.lock
"$CHORDSCOPE_MODEL_PYTHON" -m pip check
```

The implementation must supply a complete compatible lock, including the prepared `julius` wheel and output adapter dependencies. Record installation duration and bytes separately from inference. Do not claim compatibility based on version availability alone.

Run worker commands from `backend/` so `app` resolves without installing the analysis package into the model environment:

```bash
cd backend
"$CHORDSCOPE_MODEL_PYTHON" -m app.separation.assets install --model htdemucs_6s --data-root "$CHORDSCOPE_DATA_DIR"
"$CHORDSCOPE_MODEL_PYTHON" -m app.separation.worker probe --data-root "$CHORDSCOPE_DATA_DIR"
```

Expected: explicit download origin and size, full hash validation against [research.md](research.md), atomic asset readiness, and a successful probe reporting CPU, 44100 Hz stereo, four source roles, and the exact runtime. No inference-time auto-download is allowed. Restart the backend normally with `CHORDSCOPE_MODEL_PYTHON` configured; bind only to `127.0.0.1`. Run one API worker. Avoid development reloads while measuring a model job.

## 3. Automated checks before private song runs

Existing commands, from `backend/`:

```bash
.venv/bin/python -m pytest tests/test_separation.py tests/test_stems_api.py
.venv/bin/python -m pytest
.venv/bin/python -m ruff check app tests
.venv/bin/python -m ruff format --check app tests
```

Implementation will register an opt-in `model` marker (skipped by default without configured assets), permitting this separate installed-worker smoke check:

```bash
.venv/bin/python -m pytest -m model tests/test_model_worker.py
```

Expected: short, silent, mono, and 30-second synthetic inputs yield finite, correctly aligned four-stem candidate output with no network. Fake-worker tests cover malformed JSONL, process exit, memory/storage limits, global busy admission, cache identities, and retained-set recovery without downloading a model.

From `frontend/`, run existing checks and the planned transport-test script:

```bash
npm run typecheck
npm run build
npm run test:transport
```

The planned script compiles the small pure controller into temporary ignored build output and uses Node's built-in test runner, avoiding a frontend test-framework dependency. Tests verify play rejection, stale operations, paused preparation, seeking/muting, and cleanup. Actual browser timing is validated separately.

## 4. Prepare evaluation and separate the reported song

From `backend/`, planned snapshot command:

```bash
.venv/bin/python -m app.separation.evaluate prepare --track-ids 2ba1d802-acbe-45af-a652-6bad8e2f7dfa 32d79bed-c555-4c06-983e-0c1005d6ce30 ea2df55f-db54-4803-9782-066f6ce21e5b
```

Expected: a generated evaluation UUID and private location under the data root, with before-state source/analysis digests. Save that UUID as `EVALUATION_ID` for later commands. Use the original mixes to choose the nine passage boundaries before scoring.

Inspect capabilities and request candidate separation:

```bash
curl --fail http://127.0.0.1:8765/separation-methods
curl --fail -X POST 'http://127.0.0.1:8765/tracks/2ba1d802-acbe-45af-a652-6bad8e2f7dfa/stems?method=htdemucs'
curl --fail 'http://127.0.0.1:8765/tracks/2ba1d802-acbe-45af-a652-6bad8e2f7dfa/stems?method=htdemucs'
```

Open the song in the app. Expect request acknowledgement within 2 s, visible stages/progress, responsive original playback, and a completed candidate set within 5× song duration. Inspect that candidate stem lengths differ from source duration by <=50 ms, remain finite/unclipped, and retain relative volume under a shared gain. Record observed peak RSS, elapsed time, bytes, and exact model/settings/machine. Do not substitute the published model's benchmark for this measurement.

While processing, repeat the same request (same run ID expected) and request the other song (409 busy expected). After completion generate a verified DSP baseline using `method=dsp`; preserve any legacy files. Repeat sequentially for the other two songs. An explicit DSP request must not relabel an unverified legacy cache as newly verified.

## 5. Playback and persistence

For each song:

1. Select original, DSP set, and model set; solo drums/bass and use mute by keyboard. Confirm labels identify estimates and the selected method.
2. Switch sets while playing and paused; preserve position/state. Trigger layer media failure and verify visible error plus original-audio fallback.
3. Record stem/master offsets at start, middle, and end, then after three seeks. Require <=80 ms normal error and recovery to that tolerance within 1 s after user seeking/buffering finish. Check muted stems too. Instrument using the controller/media handles during validation; UI time rounding is not a timing measurement.
4. Navigate away during playback and a pending source switch; no previous-track audio may continue.
5. Restart the API with no active run, reopen each track, and verify completed results return without inference. Repeat interrupted-job recovery with synthetic test data; only that attempt's staging may be removed.

## 6. Offline and failure validation

After setup, block external network access while retaining loopback. Run a fresh short installed-model smoke separation and play cached song stems. If a fresh full reported-song run is required for SC-007, change a documented adapter/settings identity for that validation run so it cannot be satisfied by cache reuse; preserve both outputs. Record observed requests and blocking method. Environment flags alone are not proof of no network use.

Use tests/temporary synthetic data roots for destructive fault injection: missing asset, corrupt asset, invalid audio, disk write error, memory-limit termination, malformed worker output, parent termination/restart. Never corrupt the owner's original recordings or delete completed sets. Expected: clear recovery action, no partial ready result, global slot released, original playback and saved analysis intact. Compare recorded original/analysis digests after all runs and restart; repeat deterministic original-input analysis in the same backend environment with the candidate enabled and disabled.

## 7. Owner listening evaluation

Choose one audible-bass 20 s passage in each third of each song. From `backend/`, planned commands (replace variables with actual selection):

```bash
.venv/bin/python -m app.separation.evaluate passages --evaluation "$EVALUATION_ID" --track "$TRACK_ID" --starts "$EARLY_START" "$MIDDLE_START" "$LATE_START" --confirm-bass
.venv/bin/python -m app.separation.evaluate render --evaluation "$EVALUATION_ID"
```

Repeat passage entry for all three songs. Open the generated self-contained local comparison page. Expect 36 processed clips (drums/vocals × A/B × nine passages), nine original references, anonymous balanced order, and measured loudness matching <=0.5 LU with <=−1 dBTP where measurable. Silent/unmeasurable cases are flagged without extreme gain. Use the same headphones/output gain; score both concealed versions using the specification anchors. Save the score JSON to the private evaluation directory.

```bash
.venv/bin/python -m app.separation.evaluate report --evaluation "$EVALUATION_ID" --scores "$CHORDSCOPE_DATA_DIR/evaluations/$EVALUATION_ID/scores.json"
```

Expected: reveal identities only after scores are saved; evaluate all SC-001–SC-008, report every failure, and leave missing owner ratings pending. The prototype succeeds only if defined targets are met; DSP remains default unless a later explicit decision changes it. Verify no private recordings, examples, reports, model files, or worker environments appear in `git status`.
