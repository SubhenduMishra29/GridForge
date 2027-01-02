# CAD-02 — Production DWG host composition reconciliation

Date: 2027-01-02

## Baseline and preservation

- Re-fetched authoritative continuation PR #2022 before this batch.
- Baseline head: `a5d304412b50c871771570de4dc6cc8e0af896a9`.
- New branch: `cad/dwg-revision-consistent-host-composition-20270102`.
- Target: `balance/engineering-workbench-continuation-2026-12-25`.
- Previous DWG readiness PR #2276 remains open/draft/unmerged and untouched. It is a separate readiness-diagnostics tranche.
- Root `main` was not changed.

## Implemented

- Added `ui/cad/dwg_export_host.py` with `ProductionDWGPlanBuilderFactory` and `compose_production_dwg_export_workflow`.
- The factory binds the exact Application, active SLD document/DocumentManager, SLD projection, reviewed SymbolRegistry, reviewed SLD and Control coordinate transforms, and explicit Control component-to-symbol mapping.
- It composes existing `SLDExportSnapshotCapture`, `SLDProjectionDrawingSnapshotAdapter`, `SLDNodeEntityBuilder`, `ControlProjectionDrawingSnapshotAdapter` and `ControlDrawingEntityBuilder`; it does not add a CAD model or new export backend.
- Both detached discipline snapshots are captured under an outer active-project, activation-generation and Application-revision fence. The paired plans remain separate SLD-only and Control-only plans while sharing project, source revision and export identity as required by the existing multi-drawing workflow.
- Kept this UI-dependent composition at the UI host boundary. A temporary implementation under `plugins.dwg_export` was removed; the plugin package remains independent of UI imports.
- Documented the composition API and its unfulfilled production dependencies in `plugins/dwg_export/README.md`.
- Updated `audit/WORKBENCH_REMAINING_TASK_REGISTER.md` and `Modification_Register.txt`.

## Still blocked / not claimed

- No site-specific reviewed SLD or Control coordinate mappings were supplied.
- No complete externally reviewed symbol catalogue or complete Control component-to-symbol map was supplied.
- No installed ODA executable was configured or exercised.
- The new composition API is not yet wired into the normal Application startup/recovery path or New DWG Export UI action.
- Drawing Register publication/recovery acceptance, independent AutoCAD/BricsCAD interoperability and Blender panel-design integration remain open.
- The plan builder captures both SLD and Control snapshots to satisfy the existing paired export contract. Production use still requires the host to invoke the workflow within the serialized workspace/document lifecycle operation; snapshot before/after checks are not a cross-thread lock.

## Verification boundary

Source fetch-back only. No tests, imports, compilation, lint/type checks, CI/workflows, startup, runtime, GUI, ODA conversion, persistence/recovery, numerical or engineering acceptance checks were run. The API is a source foundation, not a production-ready or operationally enabled CAD export claim.
