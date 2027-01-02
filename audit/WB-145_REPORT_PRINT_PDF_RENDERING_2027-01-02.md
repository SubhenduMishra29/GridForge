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
