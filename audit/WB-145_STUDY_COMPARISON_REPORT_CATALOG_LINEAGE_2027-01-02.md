# WB-145 — Study Comparison Report Catalogue Lineage

**Date:** 2027-01-02  
**Branch:** `balance/engineering-workbench-continuation-2026-12-25`

## Source implementation

Added an immutable Studies-discipline comparison report builder in `core/application/report_document.py`. It records:
- The comparison compatibility decision, comparison scope, same-source-revision and same-activation flags, numeric comparison status and capture revision.
- Both exact live/archive execution identities, Study Case identities, project IDs, original activation generations and full source revisions.
- Archive record IDs, saved timestamps, integrity status and integrity diagnostics.
- Evidence eligibility and refusal reasons, Study Case revision/fingerprint and SLD draft document/snapshot/revision provenance.
- Base-compatible numerical deltas, exact-grid transient signal deltas, semantic event matches, discontinuity pre/post deltas, transformer earth-return comparison evidence and compatibility diagnostics.

The report envelope is captured in the current active project activation. Its source revision is attached only when the comparison itself is compatible and both source revisions exactly equal the current project revision. Otherwise the report remains an exportable immutable comparison record but cannot be used as a current-source cross-discipline package input.

Added `Application.build_study_comparison_report()`, which:
1. Captures active project, activation and revision.
2. Re-resolves the exact two live/archive execution IDs through the canonical Application comparison service.
3. Rechecks the captured project activation and revision.
4. Builds the immutable report and publishes it to the existing EngineeringReportDocument catalogue.

The Reports Comparison page now has an accessible **Publish Comparison to Engineering Reports** action. It is enabled only for the exact pair currently displayed, and the host re-resolves both identities through Application before publication. The published document then follows the existing report catalogue, project persistence, preview, export and package paths. The new action is included in the page's keyboard focus sequence and accessible metadata.

## Package lineage

The report's `comparison_execution_lineage` records use the existing Study report lineage vocabulary (`source`, `execution_record_id`, `record_id`, `saved_at`, project/activation and evidence fields). The existing package builder therefore carries both source executions into `study_execution_records` and `study_archive_records`; no parallel lineage store was added.

## Safety boundary

- Cross-generation archive comparisons preserve both original generations; they are never relabelled as same-generation.
- Live records remain current-activation scoped.
- Archive integrity remains mandatory before numerical comparison.
- Incompatible comparisons can be captured as diagnostic reports, but their missing common current source revision prevents them from entering a compatible cross-discipline package.
- No Study calculation is rerun; the report wraps the canonical comparison read model.

## Status

**WB-145: comparison report-catalog lineage source implemented; overall WB-145 remains PARTIAL.**

Remaining: genuinely managed progress/cancel for long-running operations where required, print/PDF/pagination and remaining Breaker-current/Zone/TCC package presentation. GUI, keyboard/screen-reader, save/reopen and engineering acceptance remain pending.

**Verification:** exact source fetch-back/static inspection only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, save/reopen, archive mutation, keyboard/screen-reader, numerical or engineering checks were run.
