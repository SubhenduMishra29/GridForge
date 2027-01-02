# CAD-05 — Drawing Manager production DWG readiness report

Date: 2027-01-02

## Baseline and preservation

- Re-fetched authoritative PR #2022 head before implementation: `1b91dabf5d9633e16ead060ca7a535d7d9572b58`.
- Created `cad/dwg-drawing-manager-readiness-20270102` directly from that exact SHA in Madhuri's fork.
- PR #2281 remains open/draft and was not modified. Its original base `ede85a4bede8f44f38da31753b196fe60914d472` now diverges from #2022 by 24 commits on the continuation side; its nine-commit contribution remains preserved.
- PR #2279 and other earlier DWG drafts remain untouched. Root `main` was not changed.

## Implemented

- Extended the existing `inspect_dwg_host_readiness` report to identify missing explicit SLD transform, Control transform and Control symbol mapping inputs in addition to missing configuration, ODA executable path, empty/unreviewed symbol registry and missing plan-builder factory.
- Reused the existing `ProductionDWGPlanBuilderFactory` fields as the source of transform/mapping presence. No default transforms, mappings, symbol definitions or ODA paths are supplied.
- Added **DWG Readiness…** to the existing Drawing Manager. It displays the existing readiness result and blocker identifiers without launching ODA, starting an export or mutating project/Drawing Register state.
- Bound the dialog to the canonical Application-host resources through `main.py`; readiness remains available even when no project is active because it describes deployment configuration rather than project state.
- Kept the existing New DWG Export and Recover DWG Export actions and workflow unchanged. No second export UI, CAD pipeline or readiness authority was introduced.

## Interpretation and remaining gaps

- The report is a configuration-presence assessment, not an executable launch probe, ODA conversion check, CAD interoperability test or engineering acceptance result.
- A present executable path is not proof of correct ODA version, permissions or successful conversion.
- A non-empty reviewed symbol registry is not proof that every required equipment symbol is complete.
- Presence of a Control mapping is not proof that it covers every component type in the active Control projection. Exact coverage must be validated against a captured export request.
- Approved transforms remain caller-supplied reviewed objects; this report does not approve or infer coordinate frames.
- Drawing Register publication/recovery, ODA deployment, CAD interoperability and Blender downstream panel-design acceptance remain separate operational acceptance tasks.

## Verification

Source fetch-back only. No tests, imports, compilation, lint/type checks, CI/workflows, startup, runtime, GUI, ODA execution, filesystem recovery, persistence round-trip, AutoCAD/BricsCAD interoperability, Blender execution or engineering acceptance checks were run.
