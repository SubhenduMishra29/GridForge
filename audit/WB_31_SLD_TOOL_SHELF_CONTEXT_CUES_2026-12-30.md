# WB-31 — SLD Tool Shelf category context cues

Date: 2026-12-30  
Canonical PR #2022 head immediately before branch creation: `1f7fe127134bf1b99604b2ff475d41f225b40c21`  
Scope: existing canonical ToolShelf button presentation.

## Finding

The canonical ToolShelf already renders the ordered ToolDefinition sequence, compact icon-only buttons, canonical icon-provider artwork, keyboard shortcut, description, active-tool state and UIActionRouter-derived enabled state. Its accessible description included the engineering category, but the visible tooltip/status tip omitted it. On the narrow icon-only rail used by the reference workstation, a hover revealed the tool name and optional shortcut/description but not the category grouping context.

## Correction

- Added the existing ToolDefinition category to the visible tooltip.
- The status tip inherits the same complete tooltip.
- Kept display name, first shortcut and description, and preserved existing accessible description.
- No icon artwork, tool identity, ordering, activation route, mode policy, action enablement, or runtime lifecycle changed.
- No new registry, callback, toolbar, panel or state authority introduced.

## Acceptance boundary

Source-only correction. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, icon-artwork, screenshot comparison or engineering acceptance checks were run. Verify actual symbol artwork, hover legibility, category density and active/disabled presentation in the target GUI before claiming reference parity.
