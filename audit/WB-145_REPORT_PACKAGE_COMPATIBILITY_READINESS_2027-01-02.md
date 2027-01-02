# WB-145 — Typed Engineering Report Package Readiness and Source Freshness

**Date:** 2027-01-02  
**Branch:** `balance/engineering-workbench-continuation-2026-12-25`  
**Scope:** Application-owned report package compatibility preflight and Reports presentation.

## Source findings

The immutable report document and deterministic package builder already enforced project, activation, source identity, discipline coverage and engineering revision constraints during final package assembly. The Reports view previously duplicated a subset of those checks locally using tuple/set comparisons. That UI check did not provide a typed reason contract and could drift from the Application builder.

The Reports view also labelled historical activation provenance, but did not explicitly compare the selected report's engineering input revision against the active project's current engineering revision.

## Source corrections

### Typed compatibility contract

Added to `core/application/report_package.py`:

- `EngineeringReportPackageIssue`: stable issue code, user-presentable reason and optional affected source identities.
- `EngineeringReportPackageReadiness`: typed status (`ready`, `incomplete`, `incompatible`, `unavailable`), buildability, selection count, common project/activation/revision basis, included/missing disciplines and issue collection.
- `inspect_engineering_report_package_readiness()`: read-only compatibility inspection using the same canonical document snapshot and engineering revision-basis rules as package assembly.

The inspection reports insufficient selection, invalid report source, project mismatch, activation mismatch, duplicate source identity, unsupported/missing disciplines and engineering revision mismatch. It does not create a package or recalculate any discipline.

### Application authority

Added `Application.inspect_engineering_report_package_readiness()`:

- Requires an active project.
- Requires every selected report to belong to that project and be the exact immutable object in the active project's report catalog.
- Preserves historical report activation/source provenance; it does not rebind documents to the current activation.
- Returns the typed readiness object with Application catalog/project issues added.
- Leaves final package assembly authoritative; the package builder repeats its checks.

The public `core.application` package exports the readiness types and pure inspection function.

### Reports UI

- Reports now receives the Application readiness handler through `ControlSurfaceHost`.
- The package action is enabled only when the typed Application readiness contract says `can_build`.
- The selected-report preview displays exact incompatibility/incompleteness reasons instead of maintaining a second local compatibility algorithm.
- The package action repeats readiness immediately before invoking the export handler, so a stale button state cannot bypass the Application preflight.
- Single-report preview explicitly labels the source as current, stale or unknown against active engineering input revisions.
- Multi-report preview distinguishes a compatible historical evidence package from a package based on the active project's current engineering revision. Historical packages remain buildable when internally compatible; original source provenance is preserved.

## Architecture and evidence boundary

- Report documents remain immutable snapshots.
- Application remains authoritative for active-project catalog membership and final package assembly.
- UI only presents the typed readiness decision and does not compute or rewrite engineering evidence.
- Presentation/persistence counters remain excluded from shared engineering revision equality, while each document retains its complete source revision.
- No package schema version change, parallel report catalog, second report store or discipline recalculation was introduced.

## Status

**WB-145: source tranche implemented; overall WB-145 remains PARTIAL.**

Still open: managed progress/cancel contracts for report and archive operations, broader archive/comparison lineage, print/PDF/pagination, and remaining Breaker-current/Zone/TCC evidence package integration/presentation. GUI, keyboard/screen-reader, save/reopen and engineering acceptance remain pending.

**Verification:** GitHub source fetch-back and static source inspection only. No tests, imports, compilation, lint/type checks, CI/workflows, startup, runtime, GUI, keyboard, screen-reader, numerical or engineering acceptance checks were run.


## WB-145 follow-through — live/archive Study result and comparison export lifecycle (2027-01-02)

**Source corrections applied in `ui/control/control_surface_host.py`:**
- Single Study result and two-execution comparison exports now report cancellation, success and failure through the persistent Reports operation-status surface instead of duplicate modal success/error dialogs.
- Save-dialog exceptions, cancellation, invalid selection, unavailable live/archive execution, missing service, activation failure and publication failure have distinct user-facing summaries; technical exception details remain in the status tooltip.
- Comparison export captures active project ID and activation generation before destination selection, revalidates after the dialog, after Application serialization and immediately before atomic publication. A project transition aborts publication.
- Same-directory staged output and atomic replacement remain in place; failed staging is cleaned up and no success is reported before replacement completes.
- The Application remains responsible for resolving exact live/archive execution IDs and constructing the comparison payload; the host does not recalculate or synthesize comparison values.

**Remaining WB-145:** typed package readiness/source freshness is now implemented; broader comparison report-catalog lineage, managed progress/cancel for genuinely long-running operations, print/PDF/pagination and remaining Breaker-current/Zone/TCC package presentation remain open. No artificial progress/cancellation layer was added to synchronous operations without a cancellable execution contract.

**Verification:** exact source fetch-back/static source inspection only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, save/reopen, keyboard/screen-reader, numerical or engineering checks were run.
