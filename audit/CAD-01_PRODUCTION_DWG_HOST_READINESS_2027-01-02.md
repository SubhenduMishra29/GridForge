# CAD-01 — Production DWG host activation readiness

**Date:** 2027-01-02  
**Baseline:** SubhenduMishra29/GridForge PR #2022 head `cb36db9175e33fe1010c8760ef9622fedc3db784`  
**Working branch:** `cad/dwg-production-host-readiness-20270102`

## Reconciliation

The canonical continuation already contains Panda's explicit DWG host-composition seam from the CAD-01 work: `compose_dwg_export_workflow()` activates `DWGExportPlugin` through the existing `EngineeringPluginHost`, creates the workflow from the plugin-owned exporter and a host-supplied plan-builder factory, compensates activation if builder construction fails, and carries the explicit configuration/factory through application-shell recovery. The Drawing Manager is already bound to this workflow when supplied. This tranche preserves that implementation and does not replay Panda's branch.

## Source correction

The production activation boundary now rejects:
- an empty `SymbolRegistry`;
- any registry containing an unreviewed symbol definition.

These checks occur before plugin activation and ODA backend construction, so an incomplete catalogue cannot appear production-enabled and defer failure until a requested symbol is resolved. Focused regression source covers both refusal paths and asserts that the EngineeringPluginHost remains inactive.

## Remaining production inputs

This source correction does not invent or supply:
- the installed ODA File Converter executable;
- the production reviewed symbol catalogue and its externally governed review evidence;
- reviewed SLD and Control coordinate mappings;
- the revision-consistent SLD/Control plan-builder factory and explicit Control component-to-symbol mapping.

The existing main entry point remains intentionally fail-closed without the paired explicit host inputs. The CAD plan builder must continue to use detached SLD/Application snapshots, persisted document identity, Application Control read models, and the existing Drawing Register acceptance adapter.

## Verification and disposition

- Source change committed on the Madhuri fork branch; no root/main change.
- Regression tests added but not executed.
- No imports, compilation, test execution, CI, startup, Qt runtime, ODA conversion, persistence, recovery or independent CAD interoperability checks were run.
- **Status:** production symbol-registry activation guard SOURCE IMPLEMENTED; actual production host configuration and end-to-end DWG export remain PARTIAL / NOT ACCEPTED.
- **Downstream CAD-to-Panel Design direction:** Blender is the 3D panel/cabinet design and visualization tool. GridForge remains the electrical engineering authority; a future governed exchange adapter must carry stable equipment/panel identities, dimensions, terminals, provenance and revision without allowing Blender geometry to silently mutate electrical project truth.
