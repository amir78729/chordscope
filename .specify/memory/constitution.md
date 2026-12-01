# ChordScope Constitution

## Core Principles

### I. Local-First Operation and Privacy

ChordScope MUST remain a single-user application served locally. Normal analysis,
playback, persistence, and export MUST work offline once the application and its
dependencies are installed and running. Original audio, cached layers, SQLite data,
and exports MUST stay on the user's computer. Runtime assets, including fonts, MUST
be served locally. Accounts, cloud storage, telemetry, remote APIs, and LLM
integrations MUST NOT be introduced without explicit product-owner approval under
the exception or amendment procedure.

These requirements preserve user control over recordings and remove external
service availability from the normal music-analysis workflow.

### II. Deterministic Analysis and Honest Musical Estimates

Analysis and layer separation MUST use deterministic local DSP for a fixed input,
algorithm version, configuration, and dependency environment. Hosted inference and
pretrained transcription or separation models MUST require explicit product-owner
approval before introduction.

Chords, inversions, extensions, tempo, key, and separated layers MUST be presented
as estimates. Analysis results MUST preserve confidence and explicit unknown or
no-chord states. Silence MUST NOT receive an arbitrary chord label. Uncalibrated
confidence MUST be described as a heuristic score, not a probability. Stored results
MUST include algorithm versions and sufficient analysis metadata to support
comparison and re-analysis. Accuracy claims MUST be supported by documented
evaluation using representative, legally usable audio.

Full mixes contain ambiguous musical evidence; reproducibility and visible
uncertainty are necessary for users to assess an estimate.

### III. Clear Architecture and Typed Boundaries

The browser interface MUST use React with strict TypeScript. The local service MUST
use Python with FastAPI; persistence MUST use SQLite and the local filesystem.
DSP MUST remain independent of HTTP, UI, and persistence code and MUST be
independently testable. HTTP handlers MUST validate requests and translate errors;
services MUST coordinate jobs; storage code MUST own persistence and managed paths.
Frontend API contracts MUST be explicitly typed. New dependencies and abstractions
MUST have a documented, demonstrated need. Browser functionality MUST remain
independent of future desktop-shell APIs.

These boundaries allow DSP verification without a running server or browser and
preserve the current web workflow during future desktop integration.

### IV. Safe Imports and Durable User Data

Audio files and filenames MUST be treated as untrusted input. Imports MUST validate
supported extensions, configurable upload limits, and actual decoding results.
Managed filenames MUST use generated identifiers; identifiers MUST be validated
before constructing paths. Managed files MUST remain inside the configured
application data directory. Exports MUST use an explicit user download or save
action and MAY be saved outside that directory through that action.

Operations MUST NOT modify source audio. Failed operations MUST clean up incomplete
artifacts. Destructive library actions MUST require confirmation. Schema and cache
changes MUST preserve user data or provide an explicit migration or recovery path.
Local services MUST bind to loopback and MUST restrict allowed browser origins.

Import errors, upgrades, and browser access MUST NOT silently damage or expose the
user's local library.

### V. Responsive, Accessible, Synchronized Interaction

CPU-heavy, long-running work MUST use a job model with visible status and actionable
failures and MUST NOT block the browser interface or request handlers. Playback,
waveform, chord highlighting, seeking, and layered audio MUST share a consistent
time reference. Features affecting synchronization MUST define and verify an
acceptable timing tolerance in their acceptance criteria. Core controls MUST
support keyboard access and accessible labels. Separation failures MUST leave
original playback usable.

Users must be able to inspect a track while processing continues and trust that
the displayed chord corresponds to the audible position.

### VI. Current Web Delivery and Future Desktop Portability

The current supported delivery mode is a local web interface in the user's browser
with a locally launched Python backend. A working desktop application does not
exist yet. Documentation MUST state startup commands, runtime dependencies,
supported browsers, and verified operating systems. Changes MUST preserve
portability toward Windows, macOS, and Linux and MUST disclose validation gaps.

Tauri 2 is the intended future desktop shell. Backend sidecar management, native
dialogs, installers, and desktop lifecycle checks MUST become delivery requirements
when desktop delivery is explicitly in scope. They MUST NOT block unrelated local
web features. Scaffolded or planned desktop functionality MUST NOT be described as
shipped or verified.

### VII. Evidence-Based Quality Gates

Changes MUST include meaningful verification appropriate to their risk, especially
for chord templates, segmentation, silence handling, upload validation, persistence,
API contracts, and playback synchronization. DSP changes MUST use deterministic
regression fixtures. Relevant tests, Python lint and format checks, TypeScript
checks, and builds MUST pass, or outstanding failures MUST be explicitly documented
with their scope and effect. A check MUST NOT be claimed as passed unless it ran.
Release claims MUST disclose outstanding failures affecting the delivered behavior.

User audio, generated databases, secrets, and build output MUST NOT be committed.
Audio fixtures MUST be synthetic or legally usable and approved for repository
distribution. Verification SHOULD focus on externally meaningful behavior rather
than mirroring implementation details, so refactoring does not invalidate useful
evidence.

### VIII. Small, Documented Feature Delivery

Work MUST be delivered in small, reviewable vertical slices with measurable
acceptance criteria. Existing implementation MUST be inspected before replacement.
Product goals MUST be distinguished from implementation status, and limitations
MUST be documented accurately. Relevant documentation and Memory Bank files MUST
be updated when architecture, scope, workflows, or user-visible behavior changes.
Planned features MUST NOT be represented as complete.

Detailed feature inventories and temporary implementation choices MUST remain in
specifications and implementation guidance rather than constitutional principles.

## Delivery Scope and Project Guidance

This constitution defines durable engineering and product constraints; it does not
assert that every required capability is already implemented. Existing gaps MUST
be identified in planning and status documentation. Ordinary web changes MUST be
evaluated against their own acceptance criteria without requiring completion of
the future desktop application.

AGENTS.md provides agent workflow guidance; SPEC.md describes product requirements;
README.md describes operation and limitations; memory-bank/ records durable context
and implementation status. These documents MUST distinguish the current browser
application from the future Tauri target. Conflicts MUST be flagged for
reconciliation; desktop-oriented wording MUST NOT be treated as evidence that a
working desktop product exists. Adoption review notes record identified conflicts
for reconciliation without changing those documents.

This constitution uses MUST and MUST NOT for mandatory rules, SHOULD for a
recommendation with a documented reason to depart, and MAY for a permitted choice.
Technology changes affecting mandatory architecture MUST follow governance.

## Development Workflow and Constitution Check

Before implementation, contributors MUST inspect relevant existing code, project
guidance, and Memory Bank context and MUST define measurable feature acceptance
criteria. Multi-file implementation work MUST have a short plan.

Every implementation plan and review MUST include a Constitution Check that:

- Identifies the applicable principles and the current delivery scope.
- Assesses local-only operation, deterministic estimates, architectural boundaries,
  safe persistence, responsiveness, accessibility, and synchronization as applicable.
- Names the verification needed and discloses browser or platform validation gaps.
- Records known noncompliance and any approved exception with its scope.
- Identifies documentation and Memory Bank updates required by the change.

Before declaring work complete, contributors MUST record the checks actually run
and their results, disclose unresolved failures and user-visible limitations, and
verify that implementation status matches the delivered behavior. A constitution-only
workflow MUST flag dependent documentation or template conflicts for follow-up
rather than expanding its authorized write scope.

## Governance

This constitution governs project specifications, plans, reviews, and engineering
guidance. Contributors MUST flag conflicting guidance and use the explicit current
delivery scope when assessing compliance. Dependent Spec Kit templates and commands
read the constitution at runtime; constitutional adoption does not require editing
them automatically.

An exception MUST identify the affected rule, scope, rationale, consequences, and
explicit product-owner approval. Exceptions MUST be recorded with the relevant plan
or review before the departure is implemented. An exception MUST NOT silently
redefine a principle; durable changes to a principle require an amendment.

Amendments MUST document the proposed rule changes, rationale, compatibility and
migration consequences, new version, and amendment date and MUST receive explicit
product-owner approval. Each amendment MUST review affected Spec Kit templates,
commands, and project guidance for reconciliation. Required follow-up MUST be
recorded when the amendment workflow cannot modify those artifacts. The original
ratification date MUST be preserved; the last-amended date MUST reflect the latest
adopted amendment in ISO YYYY-MM-DD format.

Constitution versions MUST follow semantic versioning:

- MAJOR: incompatible governance changes, principle removals, or redefinitions.
- MINOR: new principles or materially expanded requirements that remain compatible.
- PATCH: clarifications, wording corrections, or other non-semantic refinements.

Initial adoption is version 1.0.0. Plans and reviews MUST verify compliance using the
Constitution Check above. Temporary Sync Impact Reports MUST be removed before the
amended constitution is committed; their unresolved follow-up items MUST first be
retained in review notes or project tracking.

**Version**: 1.0.0 | **Ratified**: 2026-12-01 | **Last Amended**: 2026-12-01
