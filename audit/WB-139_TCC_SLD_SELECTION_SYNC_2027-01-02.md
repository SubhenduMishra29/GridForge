# WB-139 — TCC-to-SLD exact selection synchronization

Date: 2027-01-02

## Contribution reconciliation
- Reviewed PR #2267 from `madhuri196mishra-cpu/GridForge`, branch `protection/wb139-tcc-sld-selection-sync-20270102-r1`.
- Its combined branch was 8 commits ahead / 0 behind the stated #2022 base `57a51fa7c53c963b30cbfcba26288eaae32d4db4`.
- The PR's family-aware TCC selector overlaps the family-routing source already present in #2022. That portion was not recopied.
- The unique TCC→SLD selection action was selectively reconciled into the current #2022 file `ui/protection/protection_engineering_panels.py`; no fork history or stale full-file replacement was imported.

## Source correction applied
- Added an explicit accessible TCC-panel action to select the selected Protection function's associated SLD equipment.
- Re-resolves the current function configuration at action time, requires exactly one matching function configuration, and confirms the configuration still names the relay currently mapped to the selected TCC element.
- Uses only the explicit supported SLD trip-device target; absent such a target, uses exact shared relay/equipment identity. No name, adjacency or fuzzy matching.
- Uses the existing `SelectionManager` through `_select_curve_identity`, selecting the SLD node and canonical Protection relay together.
- Captures and rechecks active project/activation scope around the read before selection.
- Disables the action when no current project/function/relay is available and during panel disposal.

## Work-item identity
- PR #2267 labels family routing WB-140, which conflicts with canonical #2022 WB-140 = A3.20 Instrumentation MeasurementChannel/acquisition-profile authoring.
- Preserve canonical WB-140 Instrumentation identity. Treat PR #2267's family-routing label as erroneous/duplicate; family-routing source is already integrated from #2260. TCC→SLD navigation is recorded under the existing Protection WB-139 closeout, not as a second WB-140 task.

## Verification boundary
- Updated source and fetched it back from #2022.
- No tests, imports, compilation, lint/type checks, CI/workflows, startup, runtime, GUI, numerical or engineering acceptance checks were run.
- Active-workspace behavior, project-switch/multi-document edge cases, save/reopen and end-to-end engineer acceptance remain pending.
- PR #2267 remains OPEN / DRAFT / UNMERGED; no PR merge or closure was performed.
