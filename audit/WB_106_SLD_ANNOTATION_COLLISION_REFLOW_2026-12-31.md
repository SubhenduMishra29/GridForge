# WB-106 — Deterministic SLD annotation collision reflow (2026-12-31)

## Baseline
- Reconciled against freshly fetched canonical PR #2022 head: `b916d35fa1b75d930d7c53c424116f62708369c9`.
- Madhuri fork branch: `workbench/wb106-sld-annotation-reflow-20261231`.

## Existing authority retained
- The existing SLDCanvasRenderSystem remains the sole annotation layout authority.
- Existing priority ordering, density presets, viewport constraints, node/wire obstacle checks, authored-position reset, and transient (non-persisted) renderer positioning remain in place.
- No duplicate layout engine or document-layout mutation was introduced.

## Change
- For each visible annotation and each existing scale candidate, try the authored position first, then deterministic nearby positions below, above, right, left, and diagonal combinations.
- Each candidate is checked against other equipment nodes, visible wires, already placed higher-priority annotations, and the viewport bounds.
- If no candidate is clear, the annotation remains hidden as before; its scale and position are reset to the authored base so subsequent viewport changes can retry cleanly.
- Selectable terminal-block labels retain their authored position and existing drag-to-commit contract; no renderer-only relocation is applied to them.

## WB-105 compatibility
- The renderer uses the annotation priorities supplied by the projection. The WB-105 study, live measurement, and nameplate overlays are distinct annotation identities and are ordered by their existing priority values.
- This renderer-side change is generic and will apply when the dependent WB-105 projection contribution is incorporated into the continuation baseline. It does not duplicate or reimplement their data projections.

## Verification
- Static source fetch-back only.
- No tests, imports, compilation, CI/workflows, startup, runtime, GUI, screenshot comparison, numerical validation, or engineering acceptance checks were run.
