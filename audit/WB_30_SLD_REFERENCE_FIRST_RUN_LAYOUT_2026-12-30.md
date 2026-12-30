# WB-30 — SLD reference-driven first-run navigation layout

Date: 2026-12-30  
Canonical PR #2022 head re-fetched immediately before branch creation: `e0a989b7b9dfd9ac9f5c1cc58116ff42408c0eb9`  
Scope: SLD first-run/reset workspace composition, specifically project navigation visibility.

## Source finding

The current SLD editor already composes a compact left workstation column containing Project Explorer above the canonical Tool Shelf, a dominant central canvas, and a separately collapsible right Inspector. The native View/utility-rail actions and workspace preference machinery already own panel visibility and splitter geometry.

However, `SLD_EDITOR_REGIONS` in `ui/workspace/workspace_defaults.py` explicitly set the existing Explorer region to `visible=False`. This meant a fresh/reset SLD workspace showed the symbol/tool shelf but hid the project hierarchy, despite the source composition comments and the supplied ETAP-style reference requiring project/navigation context alongside the drawing tools.

## Correction

- Changed only the existing SLD Explorer region default to `visible=True`.
- Kept the existing Explorer and Tool Shelf in their shared left column; no additional pane or second navigation surface was added.
- Kept the right Inspector hidden by default so the canvas retains width until contextual inspection is requested.
- Preserved the existing canonical View action, utility-rail visibility authority, workspace preference persistence, and user-resized splitter behavior.
- Did not change canvas geometry, symbol/tool definitions, engineering annotations, topology, Core/Application state, or command routing.

## Acceptance boundary

This is a source-level correction to first-run/reset defaults, not a claim of exact rendered parity. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, responsive-layout, screenshot comparison, or engineering acceptance checks were run. Confirm the Explorer/Tool Shelf balance, canvas width, collapse/restore and saved-preference behavior in an authorized GUI review.
