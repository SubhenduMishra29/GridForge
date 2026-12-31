# WB-107 — SLD annotation profiles and presentation controls (2026-12-31)

## Baseline
- Canonical PR #2022 head: `b916d35fa1b75d930d7c53c424116f62708369c9`.
- Madhuri fork branch: `workbench/wb107-sld-annotation-profiles-20261231`.

## Implementation
- Added named Engineering, Operational, Study and Nameplate presentation profiles.
- Added independent visibility controls for authored annotations, study-result overlays, live measurements, equipment nameplates and terminal labels.
- Category resolution uses stable projected annotation identities; unknown identities default to authored annotations.
- The default Engineering profile keeps all categories visible.
- Profile and category changes use the existing SLDCanvasRenderSystem reflow authority.
- Controls affect transient graphics visibility only; no SLD document, persisted layout, Core state or engineering values are mutated.
- Existing density and zoom controls remain independent.

## Verification
- Static source fetch-back only.
- No tests, imports, compilation, CI/workflows, startup, runtime, GUI, screenshot, interaction, accessibility or engineering acceptance checks were run.
