# Research: Local Model-Based Separation Prototype

Research date: 2026-12-01. Decisions below resolve the design questions; installation, full dependency resolution, inference, quality scoring, and cross-platform execution remain implementation validation, not claimed successes.

## 1. Candidate and maintenance

**Decision**: Start with the single `htdemucs` model using official `adefossez/demucs==4.1.0`, not a four-model ensemble. Pin the runtime and checkpoint independently.

**Rationale**: Four requested sources at 44.1 kHz, a single ~84 MB safetensors asset, and current inference dependencies without torchaudio. The official maintainer's fork replaces the archived Meta repository, but the author explicitly says active development is limited. Version 4.1.0 is a published release from 2026-07-11; its source supports local safetensors and inference callbacks.

**Alternatives considered**: `htdemucs_ft` costs roughly four model passes; defer until the single model is measured. Six-source separation does not address this slice. TorchAudio's older Hybrid Demucs bundle is not HTDemucs and does not resolve weight licensing. Demucs 4.0.1 introduces older dependencies and legacy checkpoint loading. Hosted inference and training a new model are outside approved scope.

Sources: [official repository](https://github.com/adefossez/demucs), [release metadata](https://pypi.org/pypi/demucs/4.1.0/json), [pinned source](https://github.com/adefossez/demucs/tree/6a604bb002d12c4fbabb303ba64db40b5c5743f0), [dependencies](https://github.com/adefossez/demucs/blob/v4.1.0/pyproject.toml).

## 2. Weight provenance and license distinction

**Decision**: Keep this a private local experiment. Record code license and weight-license uncertainty separately; do not bundle or redistribute weights or present the prototype as a cleared commercial release.

**Rationale**: The code is MIT. The current upstream README explicitly states: “The license of the weights is not clear,” citing MUSDB research-use data and Meta training data. The older tagged README/PyPI description says MIT without this newer distinction, so it cannot establish a separate affirmative weights grant. This is a material distribution limitation, not a reason to invent another approval flow for the already requested private prototype.

**Alternatives considered**: Treating the code's MIT license as covering weights is unsupported. A user-initiated download also does not settle license terms. A future distributed release needs an appropriately licensed candidate or resolved permission; that work is outside this plan.

Sources: [current license statement](https://github.com/adefossez/demucs#license), [code LICENSE](https://github.com/adefossez/demucs/blob/main/LICENSE), [model card](https://huggingface.co/adefossez/HTDemucs/blob/main/README.md).

## 3. Isolated runtime and compatibility

**Decision**: Use an isolated native-arm64 CPython 3.11 worker environment under the application data directory. Keep the existing backend environment intact. Start with the exact direct versions below, then resolve and hash-lock the full dependency closure for the tested platform before installation.

| Component | Starting pin |
| --- | --- |
| CPython | 3.11.16 |
| Demucs | 4.1.0 |
| Torch | 2.8.0 |
| NumPy | 2.2.6 |
| sphn | 0.2.1 |
| einops | 0.8.1 |
| huggingface-hub | 0.34.4 |
| julius | 0.2.7 |
| lameenc | 1.8.1 |
| PyYAML | 6.0.2 |
| safetensors | 0.6.2 |
| tqdm | 4.67.1 |
| SoundFile (adapter output) | 0.13.1 |

Add `psutil>=6,<8` to the backend for process-tree measurements and bounded worker termination; pin the actually resolved version in the development environment record. It does not change analysis algorithms or numeric dependencies. These direct pins are a compatibility starting point, not an installed/tested lock. Build the `julius` wheel during setup, not normal offline use. Resolve worker dependencies independently; never install `demucs[train]`, torchaudio, or GPU packages for this first CPU experiment.

**Rationale**: Inspection found macOS Darwin 25.6.0, arm64, 16 GiB RAM, backend CPython 3.13.4, NumPy 2.5.5, Librosa 0.11.0, SciPy 1.18.1, SoundFile 0.14.0, FastAPI 0.165.0, and no Torch. Separate interpreters prevent model compatibility work from changing deterministic-analysis results. Torch/NumPy/sphn publish appropriate CPython 3.11 wheels for the initial machine. No cross-platform execution has been verified.

**Alternatives considered**: Installing into the active backend risks unrelated dependency changes. Containers enlarge storage/setup costs and are unnecessary for one machine. GPU/MPS acceleration adds a validation dimension; defer it. Windows/Linux x86_64 require their own CPU wheel locks; Linux wheels may require glibc >=2.28. Intel Mac, Windows ARM, and Linux ARM need separate compatibility work and are not claimed supported by this tuple. Use the official CPU index for Windows/Linux Torch to avoid inadvertently pulling CUDA packages.

Sources: [Python release](https://www.python.org/downloads/release/python-31116/), [Torch metadata](https://pypi.org/pypi/torch/2.8.0/json), [sphn metadata](https://pypi.org/pypi/sphn/0.2.1/json), [NumPy metadata](https://pypi.org/pypi/numpy/2.2.6/json), [CPU install guidance](https://pytorch.org/get-started/previous-versions/).

## 4. Explicit asset installation and offline loading

**Decision**: Install the pinned safetensors asset only through an explicit setup command, validating its size and full SHA-256. Load it directly with `demucs.hf.load_safetensors_model(local_path)`. Validate the expected class and record all asset metadata before use.

Official model repository revision: `cbc8a9b1a87023b7fd74e7b3412e6321c0eab003`.

| Asset | Bytes | SHA-256 |
| --- | --- | --- |
| `955717e8.safetensors` | 84025440 | `d9fa14133cfcc034a6758923bb3a8ca9f8dfd0b582134643bbf83f72c17576dd` |
| `htdemucs.yaml` | 21 | `239c445d0b14454d541ad8bd9bb271c9e536d267e8a4625208744cbb2e7bb66c` |
| `955717e8.json` | 12087 | `12540373de858920b60002ebfbe17738860dbf2e89df625dc3b7875af2d28491` |

Asset URLs use `https://huggingface.co/adefossez/HTDemucs/resolve/<revision>/<filename>`. Small YAML/JSON files document provenance; the direct loader uses embedded safetensors metadata, not a network model registry. Recheck the upstream metadata against these hashes during setup. No weights were downloaded during planning.

**Rationale**: `get_model("htdemucs")` may contact Hugging Face and a legacy remote fallback. A local `repo=` is designed for legacy `.th` discovery, not this safetensors asset. The direct loader reads local tensors and embedded class/init metadata. Allow only the pinned asset and `demucs.htdemucs.HTDemucs`; no arbitrary checkpoint upload or remote-code option. Set offline/telemetry-disable flags, then prove offline behavior with network blocked; flags alone are not proof.

**Alternatives considered**: Automatic first-run download undermines offline/error expectations. Legacy pickle checkpoints are unnecessary. Loading arbitrary files from user audio imports is not supported.

Sources: [local loader](https://github.com/adefossez/demucs/blob/v4.1.0/demucs/hf.py), [pretrained dispatch](https://github.com/adefossez/demucs/blob/v4.1.0/demucs/pretrained.py), [model API](https://huggingface.co/api/models/adefossez/HTDemucs?blobs=true), [pinned model metadata](https://huggingface.co/adefossez/HTDemucs/blob/cbc8a9b1a87023b7fd74e7b3412e6321c0eab003/955717e8.json).

## 5. Inference, decoding, quality, and resource limits

**Decision**: CPU float32, batch 1, split enabled, 7.8-second segment, 25% overlap, shifts 0, segment workers 0, one active track, initially four native compute threads. Use the tensor API with explicit settings, `eval()` and inference/no-gradient mode. Decode locally to 44.1 kHz stereo via FFmpeg with explicit argument lists and channel policy; preserve decoded frame count and pad/trim only inference padding. Use the upstream input normalization/restoration convention with a silent-input guard, handling an effectively zero standard deviation without division by zero. Write 24-bit PCM WAV using one set-wide gain to 0.99 headroom.

**Rationale**: Model metadata specifies 44.1 kHz, stereo, four sources, and training segment 39/5 seconds. `shifts=0` disables random-shift augmentation, not inference. The callback provides actual segment completion for progress. FFmpeg is already an app prerequisite, avoids importing Librosa into the worker, and handles current MP3/M4A sources. Mono duplicates to two channels; input with more than two channels follows an explicit documented stereo downmix. Decode/render formats are included in cache identity. Preserve relative stem gains, unlike CLI per-stem rescaling.

Cap duration at 600 s. Parent monitors worker RSS with a proposed 6 GiB termination budget, records memory pressure/resource failures, and uses a recovery watchdog of max(120 s, 10× duration). These are engineering guards to validate, not measured performance. Full-track buffers remain: four stereo float32 output arrays alone take about 808 MiB at ten minutes. Upstream splitting can retain completed chunk tensors as well as output buffers, so segment size does not establish a total-memory bound. A 30-second smoke measurement precedes full songs; a memory failure is reported rather than silently changing settings. A later lower-memory strategy creates a new settings identity and requires separate quality checks.

Observed free disk at planning: about 7.6 GiB, dynamic and not a guaranteed installation budget. Before setup resolve wheel/download/unpacked sizes; retain at least 3 GiB free after the projected installation. Before each separation require projected output + decode/staging + 1 GiB reserve. Four 44.1 kHz stereo 24-bit stems use about 1.03 GB for all three songs (~975 s), plus baselines, clips, and dependencies. Remove only prototype-owned transient downloads after successful installation; never delete existing library files or unrelated caches. Insufficient space must be reported before a large write.

**Alternatives considered**: Per-stem normalization changes the mix balance. Model input at 22.05 kHz sacrifices cymbal bandwidth. Claiming a historical README CPU-time figure for this machine is unsupported. GPU automatic selection and setting changes on failure would confound comparison.

Sources: [apply_model and callback](https://github.com/adefossez/demucs/blob/v4.1.0/demucs/apply.py), [model forward](https://github.com/adefossez/demucs/blob/v4.1.0/demucs/htdemucs.py), [normalization reference](https://github.com/adefossez/demucs/blob/v4.1.0/demucs/api.py).

## 6. Jobs, cache identity, and durable publication

**Decision**: Keep FastAPI as a lightweight supervisor, a service-owned admission lock and journal, and one isolated subprocess per candidate run. Use immutable content-identified sets, private staging outside the media mount, atomic publication, and read-only legacy compatibility. Keep run failure separate from completed-set availability.

**Rationale**: Current `app/stems.py` only serializes same-track requests, returns any cached manifest without identity validation, removes all old files before writing, and removes all track stem files on failure. Those behaviors cannot satisfy prototype retention. A separate worker protects the server from native model memory/crashes. JSONL progress plus process-tree sampling avoids exposing a second HTTP service. FastAPI's documentation recommends process separation for heavy computation; distributed Celery/Redis infrastructure is unnecessary for this single-user, single-server prototype.

**Alternatives considered**: A single latest manifest loses comparisons. Migrating/deleting legacy files risks user data. Adding SQLite job migrations, a task broker, or parallel workers expands scope. A thread importing Torch into the active backend defeats runtime isolation.

Sources: existing `backend/app/stems.py`, `backend/app/storage.py`, and [FastAPI heavy-work guidance](https://fastapi.tiangolo.com/tutorial/background-tasks/#caveat) (also retrieved through Context7's public documentation endpoint; no Context7 MCP tools are connected).

## 7. Playback and owner evaluation

**Decision**: Retain WaveSurfer as the transport and current media-element mixing, with explicit asynchronous source transitions and generation tokens. Test actual 80 ms alignment and one-second seek recovery in the browser. Preserve original playback until candidate media is ready; restore it on errors.

**Rationale**: Current hook mutes original before confirming layer playback and discards rejected `play()` promises. It keys media recreation to manifest state. Separate retained-set choice from run polling, prepare silent elements, and commit only after successful play/seek. Centralize waveform/play/pause/seek events, including muted layers. No new audio library is needed. Independent media elements are not sample-accurate; measure rather than assume the tolerance.

For listening, freeze nine bass-containing 20 s passages using originals before candidate scoring. Render matched-rate clips with FFmpeg integrated loudness measurement; match A/B within 0.5 LU when measurable, maintain ≤−1 dBTP through constant gains, and do not compress or amplify silence. Randomize/balance A/B, conceal identities until scores are saved, and report every result. Score drum and vocal artifacts separately and use the worse score for the passage acceptance gate. Owner scoring stays pending until the owner actually listens. This is an informal reference-free product comparison, not a standardized MUSHRA or reference-based SDR test.

**Alternatives considered**: Switching the whole player to Web Audio adds decoded-memory cost and scope. Sighted comparisons invite expectation/loudness bias. Automatic reference-free scoring cannot establish the owner's requested audibility result. Treating a silent vocal output as perfect isolation ignores lost voice/detail.

Sources: [WaveSurfer player API source](https://github.com/katspaugh/wavesurfer.js/blob/7.8.14/src/player.ts), [FFmpeg ebur128](https://ffmpeg.org/ffmpeg-filters.html#ebur128-1), [ITU BS.1770](https://www.itu.int/rec/R-REC-BS.1770/en), [ITU BS.1534](https://www.itu.int/rec/R-REC-BS.1534/en).

## Research completion and empirical limits

All design unknowns have a selected approach. Dependency resolution/imports, checkpoint loading, actual offline inference, processing/memory performance, output quality, browser alignment, and Windows/Linux execution remain explicit implementation checks. A failed validation must be reported and cannot be relabeled as a successful prototype. The constitutional exception is recorded in the plan; no additional owner decision is needed to begin the already approved private prototype.
