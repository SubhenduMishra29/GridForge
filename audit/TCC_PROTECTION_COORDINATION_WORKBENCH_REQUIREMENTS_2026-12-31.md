# TCC Protection Coordination Workbench — requirements and implementation record (2026-12-31)

## Product objective
Deliver a professional, integrated Time-Current Characteristic (TCC) Protection Coordination Workbench within GridForge Engineering Workbench, comparable in workflow depth to CYMTCC / EasyPower. It is not a standalone application and must share the canonical SLD, equipment, protection, project, study and revision identities.

## Reference-derived requirements

### Workbench composition
1. Native menus and compact engineering toolbars with Protection/TCC commands.
2. Hierarchical project/equipment/feeder/protection-device navigation.
3. Multiple document tabs and resizable work areas.
4. SLD and TCC plot in a coordinated split or linked workspace.
5. Contextual Inspector for equipment, protection settings, ratings and study evidence.
6. Status information for selected fault case, calculation basis, voltage basis, current units and zoom.
7. Clear separation of base Edit Mode and read-only Study Mode.

### Equipment and device coverage
Support characteristic providers for applicable:
- Fuse and fuse families.
- LV/MV breakers and thermal-magnetic/electronic trip units.
- Overcurrent and earth/ground relays.
- Reclosers.
- Motor protection devices.
- Transformer protection where an equipment-specific validated characteristic exists.
Each provider must declare supported device family, characteristic standard, input schema, units, limits, tolerances and unsupported conditions. Do not present unsupported models as calculated curves.

### TCC plot
- Positive current in amperes and operating time in seconds on base-10 logarithmic axes.
- Multiple relay/device curves on one plot.
- Device/function identity and curve-family legend.
- Phase and ground curve selection/visibility.
- Device operating bands and min/max envelopes where supplied by a provider.
- Pickup, time dial/TMS, curve family, instantaneous/high-set/low-set and applicable long-/short-time settings.
- Curve labels, pickup and operating-point annotations.
- Pan, zoom, fit, grid, axis bounds and print/export.
- Immutable sample table linked to each curve and source configuration.

### Coordination workflow
- Select feeder / fault bus / scenario and applicable study revision.
- Select primary and backup protective devices.
- Display settings and calculated device characteristics.
- Calculate operating points against validated fault-current evidence.
- Compare primary/backup operation, breaker clearing, CTI and tolerance bands.
- Identify conflicts and show exact reasons/evidence.
- Preserve study inputs, settings, provider identity/version, calculation method, result revision and engineering provenance.
- Compare scenarios and prior study revisions.

### SLD ↔ TCC synchronization
- Selecting a protective device in SLD selects/highlights its TCC curve.
- Selecting a curve highlights its canonical equipment/relay in SLD.
- Device identity, project, activation generation and study revision must match.
- No duplicate device identity or independent UI-maintained equipment registry.
- TCC curve refresh must be driven by Application read models and project/revision events.
- Current transformer scaling must use validated CT ratios and commissioning evidence; no inferred CT scaling.

### Reporting
- TCC plot and SLD protection overlay.
- Protection settings schedule and equipment ratings.
- Fault scenario and calculation basis.
- Primary/backup coordination grading, CTI and tolerance assessment.
- Provider and source evidence, project/revision, author/date and title block.
- Print preview and supported PDF/document export.

## Frozen architecture and engineering safety
- Core owns validated protection configuration and engineering truth.
- Application owns lifecycle, immutable commands, transactions, persistence, study orchestration and read models.
- UI owns plot rendering and interaction only.
- Solver/device providers remain behind the established plugin/provider boundary.
- IEC/IEEE characteristic calculations must use canonical provider implementations; no duplicate coefficients or equations in the UI.
- All currents and times must have explicit units and a declared basis.
- No invented ratings, curve settings, fault currents, device bands or calculated results.
- Unsupported or incomplete settings fail closed with actionable diagnostics.
- Study results must retain project, activation, configuration and calculation provenance.
- Transformer ANSI 87T remains blocked unless the separate winding/CT association, compensation and commissioning evidence gates are satisfied.

## Existing baseline discovered
- `core/protection/tcc_read_model.py` already defines immutable IEC/IEEE TCC point and read-model contracts and delegates curve generation to canonical IEC/IEEE calculation functions.
- `Application.read_protection_tcc_curves()` already projects configured inverse-time relay elements into immutable TCC read models and returns diagnostics instead of partial curves.
- `ui/protection/protection_engineering_panels.py` already contains a ProtectionTCCPanel and a separate ProtectionCoordinationStudyPanel backed by Application read models.
- Existing coordination read models and study result grading are preserved; this work does not create a parallel calculation or grading engine.

## Implemented first TCC slice in this contribution
- Exposed Qt's `QLogValueAxis` through the single `ui.core.qt` boundary.
- Changed ProtectionTCCPanel to use true base-10 logarithmic axes while retaining physical current (A) and time (s) values in plotted series. Axis tick labels now show engineering values rather than log10-transformed coordinates.
- Added multiple-relay selection aggregation: selected relay identities are resolved against the canonical Protection read model, and their configured inverse-time element curves are shown together.
- Curve keys/legends include relay and element identity, preserving separation between same-named elements on different relays.
- Retained the explicit limitation that curve current values use configured pickup basis and CT scaling is not inferred.
- Made TCC panel disposal idempotent and released selection-manager/Application references after disconnecting the exact retained callback.

## Remaining TCC implementation backlog
- TCC-02: validated characteristic-provider contract for fuse, breaker/trip-unit, recloser, motor and supported transformer device families.
- TCC-03: device-specific operating bands, tolerance envelopes, instantaneous and definite-time overlays.
- TCC-04: phase/ground filters, curve visibility, device selection and per-curve annotations.
- TCC-05: coordinated SLD↔TCC selection/highlighting and exact device identity mapping.
- TCC-06: feeder/fault-bus/scenario selection and study-revision binding.
- TCC-07: primary/backup grading integration, fault-current operating points and coordination conflict diagnostics.
- TCC-08: TCC plot zoom/pan/fit, axis/grid controls and persistent view preferences.
- TCC-09: TCC report, settings schedule, title block, print preview and export.
- TCC-10: complete device provider coverage, save/reopen, comparison and engineering acceptance.
- Existing ProtectionTCCPanel remains an Inspector tab today; the full SLD+TCC split workspace and bidirectional SLD synchronization are not yet implemented.

## Verification
Source fetch-back/static inspection only. No tests, imports, compilation, lint/type checks, CI/workflows, startup, GUI, Qt event-loop, numerical curve validation, CT scaling validation, device-family acceptance, report round-trip or protection execution were run.


## 2026-12-31 — WB-113 phase/ground and grid presentation controls

- Added independent Phase overcurrent (ANSI 51) and Ground overcurrent (ANSI 51N) visibility controls to the existing TCC panel. They filter the displayed immutable Application-projected curves and corresponding sample rows; they do not modify protection settings or recompute characteristics.
- Added a logarithmic grid visibility control for major and minor grid lines on both axes.
- Controls are accessible by name and description and default to showing both curve families and the logarithmic grid.
- The existing Application read model remains the sole source of curve data. No fuse, breaker, trip-unit or recloser characteristic provider is claimed by this slice.
- Source-only change. No imports, compilation, tests, runtime, GUI, chart interaction or numerical checks were run.


## WB-114 — integrated TCC workbench implementation record (2026-12-31)

### Implemented in source
- Reconciled this work against the latest fetched canonical PR #2022 continuation head before applying the TCC changes. Existing WB-112 lifecycle and WB-113 phase/ground/grid contributions were already present in that baseline and were preserved.
- Moved the TCC panel out of the Inspector-only tab and into a resizable horizontal SLD/TCC split surface. The shared Protection selection manager remains the selection authority.
- TCC curve selection through the plot series or sample table selects the same canonical identity in both SLD `NODE` and Protection selection domains; SLD/Protection selections feed the TCC projection. No second device registry is created. The bridge assumes the selected SLD node and Protection relay expose the same canonical identity; non-identical equipment-to-relay associations are not inferred.
- Added per-curve visibility controls, pickup-current reference lines, selectable annotations, fit-to-data, logarithmic zoom-in/zoom-out, and major/minor logarithmic grid visibility.
- Added a fault-scenario selector populated only from active-project, matching-activation Protection Study results. Selected study-supplied coordination operating points are plotted only when both current and time are finite and positive. No fault current or operating time is calculated by the UI.
- Added CSV export of the immutable curve sample schedule, with project ID and activation generation in the exported header, plus an HTML report containing curve samples and available study coordination grades with study ID/source revision. Both exports are refused if the active project/activation changed.
- Added chart pan controls alongside fit and logarithmic zoom-in/zoom-out.
- Preserved Application read-model authority and IEC/IEEE Core calculation authority.

### Explicit coverage limits and blocked acceptance
- The repository exposes canonical IEC/IEEE inverse-time relay curve generation and Protection Study coordination grading. No validated characteristic-provider implementations or manufacturer curve datasets were found for fuse families, LV/MV breakers and trip units, reclosers, motor protection devices, or transformer-specific curves. Those curves remain unavailable; the UI reports this limitation and does not synthesize approximations.
- Provider-supplied operating bands/tolerance envelopes and device-specific long-/short-time, instantaneous and high-set overlays are not yet integrated into the TCC plot. Study-provided operating points are not a substitute for those characteristic envelopes.
- The existing Study engine remains the authority for coordination grading and evidence; this UI work does not create a second grading engine. Fault-bus selection is represented through completed Protection Study fault scenarios, not an independent editable fault-bus authoring workflow.
- CSV sample export is implemented; a TCC title-block report, print preview and PDF/document export are not yet implemented.
- Curve selection is linked across canonical NODE and PROTECTION domains when both surfaces expose the same identity. A distinct equipment-to-relay association resolver is still required for non-identical identities.
- Saved axis bounds/view preferences, scenario/revision comparison, settings schedules, print preview/PDF export and complete device-family acceptance remain open.

### Verification boundary
Changed source files were fetched back from GitHub. No imports, compilation, tests, lint/type checks, CI, startup, GUI/Qt interaction, numerical validation, manufacturer data verification, project transition, export round-trip or protection execution checks were run. This is a substantial source implementation, not a claim that all product requirements or engineering acceptance are complete.
