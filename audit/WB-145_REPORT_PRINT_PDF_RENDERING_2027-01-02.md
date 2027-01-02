# WB-145 — Engineering report print and PDF rendering

**Date:** 2027-01-02  
**Branch:** `balance/engineering-workbench-continuation-2026-12-25`  
**Scope:** User-facing print/PDF rendering for immutable Application engineering report documents and compatible cross-discipline packages.

## Source changes

- Added `ui/reporting/engineering_report_renderer.py` with a single presentation renderer for `gridforge.engineering-report` and `gridforge.engineering-report-package` payloads.
- The renderer accepts detached mappings only, recursively normalizes immutable mappings/sequences, rejects non-finite numeric values, escapes all authored report text, and preserves report/package provenance, section status, diagnostics and records.
- Uses Qt `QTextDocument` with A4 page geometry and margins. Qt document pagination flows long sections and record tables across pages for both PDF and native printing; no report-side calculation or evidence mutation is performed.
- Added atomic PDF publication in `ControlSurfaceHost`: Application exports the exact selected catalog document or revalidates the selected package, the renderer writes to a same-directory staged PDF, non-empty output is required, and `os.replace` publishes only after rendering succeeds. Failed stages are removed.
- Added a native `QPrintDialog` workflow using the same renderer. Cancellation is reported distinctly and does not claim a print job was submitted.
- Added accessible Reports actions for PDF export and print. One selected report is rendered directly; multiple selected reports require the Application typed package-readiness decision before rendering a package.
- Exposed the required Qt printing/PDF primitives only through `ui/core/qt.py`.

## Authority and safety boundaries

- Application remains authoritative for report catalog membership, immutable document export and package compatibility.
- UI rendering consumes the canonical JSON projection; it does not rebuild Study, Protection, Control or SLD evidence.
- Historical activation and source-revision provenance is rendered as authored; it is never rebound to the current project.
- Package selection is rechecked through the Application readiness/export path before PDF or print.
- Existing JSON export remains available and unchanged.

## Remaining WB-145 work

- Complete the remaining Protection evidence presentation/selection coverage for Breaker-current, Zone and TCC sections where not already present in the exact report source.
- Define a genuinely managed progress/cancellation contract only for operations that become long-running; no artificial progress UI was added around synchronous work.
- Verify PDF/print pagination, table readability, printer settings, failure recovery, keyboard/screen-reader flow and parity with the report artifact references during the authorized acceptance phase.

## Verification boundary

Exact GitHub source fetch-back and static source inspection only. No tests, imports, compilation, lint/type checks, CI/workflows, startup, runtime, GUI, PDF generation, printer invocation, numerical or engineering acceptance checks were run.

## WB-145 source-completion addendum — report publication refresh and package evidence (2027-01-02)

### Automatic catalog publication refresh
- Added the immutable project-scoped `EngineeringReportPublished` Application event. Application publishes it only when a new immutable report snapshot enters the session catalog; duplicate identical snapshots do not emit duplicate refresh events.
- ReportsWorkspaceView subscribes to the event bus through a weak callback and queues refresh onto its Qt owner thread. It accepts the refresh only when the event project ID and activation generation still match the active project.
- Reports catalog refresh preserves selection by the exact `(project_id, activation_generation, source_identity)` key. New Control, Protection, TCC, SLD and Studies reports therefore appear without requiring an unrelated workspace switch, and existing selected evidence remains selected when still present.
- Subscription teardown is explicit and retryable; QObject destruction also unsubscribes the exact callback so the event bus does not retain a dead Reports view.

### Protection evidence coverage — source trace
- Protection cycle report contains the dedicated `protection_zones_and_breaker_duty` section. Zone membership, feeder-root, CT sequence, trip targets, ANSI 67/time-grading evidence and exact Breaker duty evidence are retained with project/activation/topology/scenario scope diagnostics.
- Breaker duty evidence preserves exact terminal role, A/B/C conductor identities and phase currents, symmetrical-RMS basis, fault-current magnitude, voltage and interrupting rating; incomplete or mismatched evidence remains partial/unavailable rather than being inferred.
- TCC coordination is a separate immutable Protection report with provider/version/characteristic identity, samples, provider tolerance bands, coordination grades, commissioned Breaker timing evidence and diagnostics. The engineer-facing Save-to-Engineering-Reports action publishes it to the same Application catalog.
- Short-Circuit Study report documents wrap the complete lossless Study export payload, preserving the exact Study execution and result evidence. The renderer recursively presents the nested records without recalculation.
- The package builder accepts multiple distinct report documents from the same discipline while enforcing one project, activation and engineering revision basis, unique source identities and complete four-discipline coverage. The selected package can therefore include Protection cycle/Zone/Breaker evidence plus the separate TCC report alongside SLD, Control and Studies evidence.

### Progress/cancellation decision
- Report generation and export remain synchronous snapshot/serialization operations. No long-running cancellable task contract currently exists. Do not add simulated progress or cancellation controls; if a future report producer becomes asynchronous or materially long-running, it must introduce a real managed task contract with cancellation acknowledgement, terminal state and source-scope fencing before UI progress/cancel is added.

### Final source disposition
- **WB-145 REPORTS/STUDIES SOURCE COMPLETE — ACCEPTANCE PENDING.**
- Remaining work is verification/acceptance: PDF pagination/readability, printer settings, failure recovery, keyboard/screen-reader behavior, project save/close/reopen, report-package round-trip and exact IEC 909 reference layout parity.
- No tests, imports, compilation, lint/type checks, CI/workflows, startup, runtime, GUI, PDF generation, printer invocation, archive mutation, numerical or engineering checks were run.
