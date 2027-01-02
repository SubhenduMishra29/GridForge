# CAD-06 — Control DWG mapping coverage preflight

Date: 2027-01-02

## Baseline and preservation

- Authoritative PR #2022 head re-fetched before this batch: `899c4111e3629b1f861a749a4df8f05d73c2285b`.
- PR #2284's CAD-05 Drawing Manager readiness changes were selectively carried onto this exact baseline; #2284 itself remains untouched and open/draft.
- New branch: `cad/dwg-control-mapping-coverage-20270102`.
- No root `main` commit, merge, force update or history rewrite.

## Implementation

- Added immutable `ControlSymbolMappingCoverage` and pure `inspect_control_symbol_mapping()` in the existing DWG Control entity builder.
- Coverage is calculated from the exact `ControlProgramReadModel` provided by `ControlProjectionDrawingSnapshotAdapter`, not from ControlCanvas or UI geometry.
- For every component type actually present in the snapshot, the preflight checks:
  - An explicit component-type-to-symbol mapping exists.
  - The selected profile resolves the mapped symbol definition and it is reviewed.
  - The definition has every named input/output terminal anchor required by all instances of that component type.
- It also reports mapping entries unused by the current snapshot. These are informational and do not fail coverage because the supplied mapping may intentionally cover other supported component types not instantiated in this program.
- `ControlDrawingEntityBuilder.build()` runs the preflight before generating any entities and aggregates all missing mapping, unresolved/unreviewed symbol and missing-anchor findings into one fail-closed error.
- Existing entity provenance continues to record the resolved symbol definition, version, review evidence and registry fingerprint. The final drawing plan therefore contains the mapping actually used by each component INSERT.
- Exported the coverage API from the existing `plugins.dwg_export` package and documented the boundary.

## Scope

This closes the source-level gap where the builder reported only the first missing mapping/anchor encountered. It does not certify that symbol artwork is electrically correct, that reviewer evidence is independently authenticated, or that the catalogue covers every component type that might exist in future programs. It validates the actual snapshot and selected symbol profile for each export.

## Verification

Added source tests for missing/unused type reporting, missing port-anchor reporting and aggregated fail-closed errors. Tests were not run. No imports, compilation, lint/type checks, CI/workflows, startup, runtime, GUI, ODA conversion, CAD interoperability, Blender execution or engineering acceptance checks were run.
