# CAD-03 — Request-scoped production DWG host capture

Date: 2027-01-02

## Baseline and contribution reconciliation

- Re-fetched authoritative PR #2022 head: `ede85a4bede8f44f38da31753b196fe60914d472`.
- Created a new Madhuri implementation branch directly from that exact baseline: `cad/dwg-request-scoped-host-capture-20270102`.
- Audited the 37 commits advanced on #2022 since the prior DWG host contribution base. They concern transformer profile lifecycle, telemetry bindings, persistence, UI authoring and registers. No DWG production host source path overlaps were found; the shared register files were appended against the latest baseline rather than copied from the older contribution.
- Preserved PRs #2275–#2279 and their branch histories. No contributor branch was force-updated, merged or closed. Root `main` was not changed.

## Existing source reused

- Reused the canonical Application, EngineeringPluginHost and existing Drawing Manager export route.
- Reused the existing detached SLD snapshot capture and Application Control read model adapters.
- Reused reviewed SLD/Control coordinate-transform contracts, symbol registry, immutable DrawingPlan factory, ODA backend and Drawing Register publication adapter.
- Reapplied the deferred `dwg_host_composition_factory` injection and recovery-shell rebinding from the existing CAD-03 contribution; no second export UI or CAD pipeline was introduced.

## Corrected host gap

The previous production host captured SLD and Control together in `begin_export`, regardless of the requested drawing types. This made an SLD-only export depend on a valid Control read model and Control symbol mapping, and a Control-only export depend on an active SLD document and SLD coordinate transform. That contradicted the workflow's existing separate-drawing request contract.

The host now receives the exact requested drawing types from `DWGExportWorkflow` and captures only those sources:

- SLD-only: requires the active project/document, reviewed SLD coordinate transform and reviewed symbol definitions; it does not require Control state or mappings.
- Control-only: requires the active project, reviewed Control coordinate transform, explicit Control component-to-symbol mapping and reviewed symbol definitions; it does not require an active SLD document or SLD transform.
- Combined SLD + Control: captures both and rejects project, activation or Application revision disagreement. Both plans share one export identity.

The builder still resolves project/document state at export time, detaches source data, fences project activation and Application revision, and clears its export-scoped state in the workflow's `finally` boundary.

## Blender boundary

This tranche composes the existing production DWG export host. It does not create a second CAD implementation and does not convert 2D SLD/DWG symbols into invented 3D solids. Blender remains a downstream panel-design/visualization consumer; its governed 3D interchange must be supplied from explicit panel/equipment geometry and canonical GridForge identities, not inferred from DWG or SLD coordinates.

## Remaining production dependencies

- Installed and deployment-configured ODA File Converter executable.
- Complete independently reviewed symbol catalogue and evidence.
- Approved SLD coordinate transform for SLD exports.
- Approved Control coordinate transform and complete component-to-symbol mapping for Control exports.
- Deployment configuration callback invoking `make_production_dwg_host_composition_factory`.
- ODA conversion, Drawing Register publication/recovery, independent AutoCAD/BricsCAD interoperability and Blender downstream panel-design acceptance.

## Verification

Source fetch-back only. No tests, imports, compilation, lint/type checks, CI/workflows, startup, runtime, GUI, ODA conversion, filesystem recovery, persistence, independent CAD interoperability, Blender execution or engineering acceptance checks were run.
