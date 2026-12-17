# Feature Specification: Local Model-Based Separation Prototype

**Feature Branch**: `main` (existing branch; no branch hook configured)

**Created**: 2026-12-01

**Status**: Draft — validated for planning; prototype not implemented

**Input**: User description: "lets start with a local prototype on your machine using your example songs. the app is up on http://localhost:5173/"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Hear Cleaner Instrument Layers (Priority: P1)

As a listener practicing or studying a song, I want to separate an existing local track into estimated drums, bass, vocals, and other accompaniment so that I can hear the part I am studying with less interference.

**Why this priority**: The current drum layer contains other instruments, and centered bass harmonics enter the vocal layer. Audible improvement on the reported song is the prototype's primary value.

**Independent Test**: Open the reported track, request model-based separation, and listen to individual layers and combinations without needing a formal evaluation report.

**Acceptance Scenarios**:

1. **Given** the existing song "SABABA 5 - Ça va Ça va" is open, **When** the user starts local model-based separation, **Then** the app acknowledges the request, shows processing status, and makes four named estimated layers available or shows an actionable failure.
2. **Given** completed layers, **When** the user enables only drums or only bass, **Then** only that layer is audible and follows the displayed song position within 80 milliseconds during normal playback and after seeking has settled.
3. **Given** generated layers, **When** the user switches to original playback or another song, **Then** the previous layers stop sounding and the selected playback source remains usable.
4. **Given** installed prototype assets, **When** the user separates a song with external network access disabled, **Then** separation and playback complete locally without uploading audio.

---

### User Story 2 - Preserve Analysis and Recover from Problems (Priority: P1)

As a library user, I want separation experiments to preserve my original recording, musical analysis, and previous usable layers so that I can continue listening when a prototype run fails.

**Why this priority**: A more demanding separator must not damage the library or change chord, key, and tempo behavior.

**Independent Test**: Record a track's analysis and layer availability, induce a failed separation, then reopen the track and verify that the recording, analysis, and previous layers remain usable.

**Acceptance Scenarios**:

1. **Given** saved chord, key, tempo, and progression estimates, **When** separation succeeds or fails, **Then** all saved analysis values and original audio remain unchanged.
2. **Given** previous DSP layers, **When** the user requests model-based separation, **Then** the old result is not presented as a model result and remains available for comparison and recovery.
3. **Given** missing assets, unreadable input, insufficient resources, or an interrupted run, **When** processing cannot complete, **Then** the app explains the failure and recovery action, does not expose partial layers as ready, and still permits original playback.
4. **Given** completed results, **When** the app restarts and the song is reopened, **Then** results are reusable without another separation run and identify the method that produced them.

---

### User Story 3 - Compare Quality Before Choosing a Default (Priority: P2)

As the product owner, I want matched listening examples and processing measurements for the current separator and prototype so that I can decide whether improved isolation justifies the local resource cost.

**Why this priority**: Successful processing alone does not demonstrate cleaner separation. The decision must account for leakage, missing musical detail, artifacts, and processing time.

**Independent Test**: With baseline and candidate results available, compare fixed listening passages and inspect a local evaluation report without starting a new run.

**Acceptance Scenarios**:

1. **Given** the three existing library songs, **When** evaluation is prepared, **Then** each has three fixed 20-second passages representing early, middle, and late sections, recorded before candidate scoring and reused for both methods.
2. **Given** paired results, **When** the owner compares a passage, **Then** examples have matched listening loudness, identifying labels are hidden until scoring is recorded, and drum leakage, drum detail, bass leakage into vocals, and artifacts are scored separately.
3. **Given** completed evaluation runs, **When** the report is reviewed, **Then** it identifies songs, passages, separator versions and settings, machine, processing duration, peak memory, output storage, scores, failures, and limitations without claiming perfect isolation.

---

### Edge Cases

- Silent or instrument-free passages: layers remain finite and silent where appropriate; the prototype does not manufacture audible parts for absent instruments.
- Mono sources: four time-aligned estimates are produced without claiming to recover original stereo placement.
- Very short or corrupt recordings: valid short recordings retain their duration; undecodable input fails without exposing a ready result.
- Tracks over the existing 10-minute limit: the request is rejected before expensive processing and explains the supported duration.
- Repeated requests: one separation runs at a time; duplicate requests report that run and requests for another track report that the prototype is busy.
- Missing or interrupted asset installation: original playback and DSP analysis remain available; the app explains how to complete setup.
- Insufficient memory, disk space, or application shutdown: incomplete output is not offered for playback and cannot overwrite a successful result.
- Navigation and repeated seeks: playback never mixes different tracks; synchronization is assessed after seeking and buffering settle.
- Recordings without voice: residual leakage in a vocal estimate does not constitute a claim that a voice was detected.
- No isolated reference recordings: owner listening judgments are identified as such; reference-based isolation scores are not invented.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Users MUST be able to request optional local model-based separation for an existing library track of up to 10 minutes and obtain four estimated layers: drums, bass, vocals, and other accompaniment. Story 1 scenarios 1–2 and the duration edge case verify this requirement.
- **FR-002**: Audio, results, and evaluation records MUST remain on the user's computer. Once dependencies and model assets are installed, separation MUST work without external network access. Setup MUST disclose required asset downloads and MUST NOT upload audio. Story 1 scenario 4 verifies offline operation.
- **FR-003**: Separation MUST leave original audio and saved musical analysis unchanged. Chord, key, and tempo estimation MUST continue using deterministic analysis of the original recording independently of generated layers. Story 2 scenario 1 and repeat-analysis comparisons verify this requirement.
- **FR-004**: Users MUST see whether the prototype is unavailable, idle, processing, ready, or failed, with progress or a current stage and an actionable failure explanation. Processing MUST allow original playback and library navigation to continue. Stories 1–2 verify successful and failed operations.
- **FR-005**: Users MUST be able to switch between original audio and candidate layers and hear any one layer alone using keyboard-accessible, labeled controls. Layer playback MUST stay within 80 milliseconds of the displayed position during normal playback and return to that tolerance within one second after seeking and buffering settle. Story 1 scenarios 2–3 verify this requirement.
- **FR-006**: Baseline and candidate results MUST be distinguishable and retained for comparison. Reusing a completed result MUST require the same source, separator version, and settings; different methods or configurations MUST produce distinct results. Story 2 scenarios 2 and 4 verify this requirement.
- **FR-007**: Failed or interrupted runs MUST preserve originals, analysis, and completed layers. Partial results MUST NOT be marked ready, and incomplete artifacts MUST be removed during failure handling or recovery after restart. Story 2 scenario 3 and interruption checks verify this requirement.
- **FR-008**: Separation MUST be limited to one active run, with clear duplicate and busy responses. Missing assets, invalid audio, and insufficient memory or storage MUST NOT disable original playback. The repeated-request and resource-failure edge cases verify this requirement.
- **FR-009**: Evaluation MUST cover the three library tracks listed in Assumptions with three fixed 20-second passages per song, retaining matched baseline and candidate examples and owner scores. Story 3 scenarios 1–2 verify this requirement.
- **FR-010**: Evaluation MUST record elapsed separation time, peak memory, output storage, the tested machine, separator identity and settings, setup prerequisites, and failed runs. Reports MUST distinguish one-time setup cost from processing cost and disclose operating systems actually tested. Story 3 scenario 3 verifies this requirement.
- **FR-011**: Layer descriptions and evaluation conclusions MUST describe separation as an estimate and disclose remaining leakage, artifacts, and missing detail. No control or report may promise complete isolation or equate layer existence with instrument detection. Review of the listening workflow and report verifies this requirement.
- **FR-012**: The owner's recordings and generated listening examples MUST be used only for local evaluation and MUST NOT be committed or redistributed. Any distributable verification audio MUST have documented permission for that use. Artifact-location and deliverable review verify this requirement.

### Key Entities *(include if feature involves data)*

- **Library Track**: Existing local recording identified by name, identifier, duration, and saved analysis; source for separation and comparison.
- **Separation Method**: Baseline DSP or local pretrained candidate, identified by version and settings.
- **Separation Run**: One processing attempt with source, method, status, stage or progress, timing, resource measurements, and failure reason.
- **Layer Set**: Completed named estimates associated with their source and method and retained for repeat listening.
- **Evaluation Record**: Matched passage boundaries, anonymous listening labels and revealed identities, individual owner scores, performance measurements, and a decision against the success criteria.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: All three songs complete separation on the current development machine without resource failure, each producing four playable estimates covering the full recording within 50 milliseconds of its duration, without truncation or added clipped samples.
- **SC-002**: In at least seven of nine fixed passages, the owner scores candidate drum leakage at least one point better than baseline on a five-point scale (1 = dominant unwanted instruments, 3 = noticeable but usable leakage, 5 = no audible leakage). At least two of the reported song's three passages meet this improvement threshold.
- **SC-003**: In at least seven of nine passages, bass leakage into candidate vocals scores no worse than baseline and at least 4/5 (1 = dominant bass, 3 = clearly audible bass, 5 = no audible bass). At least two passages in the reported song improve by one point or more. Selected passages contain audible bass in the original mix.
- **SC-004**: In at least seven of nine passages, candidate drum detail and freedom from artifacts each score at least 3/5 and no more than one point below baseline. Detail anchors: 1 = most hits or cymbal detail missing, 3 = usable with some loss, 5 = clearly preserved. Artifact anchors: 1 = distracting distortion, 3 = noticeable but usable, 5 = no distracting artificial noise.
- **SC-005**: Requests show acknowledgement within two seconds; each song completes separation within five times its duration after installation. Peak memory and output storage are recorded for all runs. During processing, the owner can start original playback or open another song within two seconds, excluding initial audio loading.
- **SC-006**: All three tracks retain identical originals and saved analysis after successful runs, induced failures, and restart. Repeating musical analysis on a fixed input with the same analysis version, settings, and dependency environment produces identical chord, key, and tempo values regardless of whether model-based separation is enabled.
- **SC-007**: After setup, an offline run completes separation and playback for the reported track with zero external network requests. Completed results reopen within two seconds, excluding audio buffering, without another separation run.
- **SC-008**: For each song, playback position checks at the start, middle, end, and after three seeks meet the 80-millisecond tolerance during normal playback and return to that tolerance within one second after seek and buffering completion. Failure checks for missing assets, invalid input, interrupted work, and insufficient resources preserve original playback and completed results in every case.

Quality scores are acceptance targets for adoption, not claims about results already achieved. Missed targets must be reported, and a failing candidate must not be promoted as a successful replacement.

## Assumptions

- **Scope**: This prototype extends the existing local browser app at `http://localhost:5173/` and is evaluated on the current development machine. Production installers, bundled distribution, automatic hardware selection, public benchmarks, and verification of all desktop operating systems are outside this slice. Planning must preserve future portability and disclose validation limits.
- **Evaluation songs**: "Your example songs" means the owner's three existing library tracks, not recordings supplied by the agent: "SABABA 5 - Ça va Ça va.mp3" (track `2ba1d802-acbe-45af-a652-6bad8e2f7dfa`, about 4:24), "03. Magma.mp3" (about 9:06), and "Bcalm & Banks - Nature Valley (feat. Juliàn) - musicgeek.ir.mp3" (about 2:45). All are within the existing duration limit. Originals remain private local evaluation material.
- **Comparison protocol**: Before scoring, choose one bass-containing 20-second passage from each third of each recording. Reuse boundaries across methods, match listening loudness without changing originals, and hide method identity during scoring. The owner performs listening judgments. Original isolated stems are unavailable, so no reference-quality score is assumed.
- **Model dependency**: A locally runnable pretrained separator and compatible, legally usable model assets are required. The plan selects and documents a candidate, compatible dependencies, license terms, setup steps, storage location, and resource budget. No model is assumed installed or validated by this specification.
- **Setup**: Initial dependency and model installation may require an explicit download of software and weights. Audio never leaves the machine. Normal separation, musical analysis, and playback work offline after setup, without an account or external inference service.
- **Approved exception**: Constitution principle II requires explicit owner approval for pretrained separation. On 2026-12-01, after discussing a local pretrained separation prototype with deterministic chord, key, and tempo analysis, the owner instructed: "lets start with a local prototype on your machine using your example songs." This authorizes pretrained models for optional local layer separation in this prototype only. The rationale is the demonstrated inability of simple frequency and stereo rules to distinguish overlapping instruments. Consequences include additional local assets, compute cost, and estimated outputs with possible artifacts. It does not authorize model-based musical analysis, hosted processing, or a permanent default change. The implementation plan and review MUST repeat this scoped exception before implementation, as governance requires.
- **Guidance reconciliation**: Prior Memory Bank and product wording excludes trained-model separation. This specification records the newly approved prototype scope; scope notes are updated alongside it while implementation status remains unchanged. This is not a constitutional amendment. Remaining conflicting product guidance must be reconciled in planning before implementation.
