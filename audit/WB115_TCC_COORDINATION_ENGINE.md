# WB-115 — breaker timing evidence and TCC binding checkpoint

## New evidence contract

- Added immutable, project-scoped `BreakerTimingEvidence` with explicit breaker identity, test type, measured seconds, recorded acceptance interval, pole scope, test instrument/calibration identity, operator, timestamp, project revision, optional Protection function and trip-circuit references, and review disposition.
- Supported observations distinguish opening, closing, trip-to-contact-separation, trip-to-full-clearing and pole synchronism. A configured clearing-time value is never treated as a measured observation.
- The record exposes only a comparison against the recorded acceptance interval; that comparison does not grant acceptance. `accepted`/`rejected` requires reviewer identity and review timestamp.
- Added a compare-and-swap evidence manager and Application command-producing service/handler with project activation fencing and undo registration.

## TCC composition

- TCC coordination accepts typed breaker timing evidence as a separate input and retains exact matching records in the immutable snapshot.
- Evidence is matched by project, breaker and (when present) Protection function. Only an accepted `trip_to_full_clearing` record satisfies the breaker timing evidence diagnostic.
- Missing, wrong-project, wrong-function or unreviewed records remain visible as incomplete evidence; they are not promoted to proof.
- Existing Protection Study coordination grades remain the sole source of operating-time/CTI results. TCC does not operate breakers or derive measured timing.

## Integration boundary still open

- The new service/handler is not yet registered in the Application composition root, and the new record is not yet included in the canonical project-package load/save/clone/history codecs. The TCC builder can consume explicitly supplied records, but no claim is made that records are automatically loaded from an active project or available through a connected UI.
- Full application wiring and persistence are the next integration tasks. This checkpoint does not create a parallel persistence store or mutate existing CT commissioning evidence.
- Tests/imports/compilation/CI/runtime/numerical/GUI checks were not run. Source-only, unaccepted.


## WB-115 lifecycle integration correction — 2026-12-31

- Registered breaker timing evidence manager, Application command handler factory and command-producing service in the Application composition root.
- Project activation atomically restores candidate-project breaker timing records and includes them in the compensation snapshot for failed activation rollback.
- Canonical project persistence now includes typed breaker timing evidence in LoadedProject, strict project-scoped deserialization, save serialization and canonical field allowlist. Existing recursive project_id rebinding covers clone/fork identity.
- Added TCCCoordinationApplicationService to source breaker timing evidence from the active project service automatically. Provider curves remain supplied by validated provider integration; no curves are fabricated.
- Workbench UI binding and provider registry composition remain outstanding. No tests, imports, compilation, runtime, GUI or numerical verification performed.
