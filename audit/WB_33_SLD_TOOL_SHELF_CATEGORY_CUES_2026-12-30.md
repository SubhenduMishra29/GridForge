# WB-33 — Canonical engineering category cues in compact SLD Tool Shelf

Date: 2026-12-30  
Contribution: Madhuri PR #2185  
Scope: Existing ToolShelf button tooltip and status tip.

## Finding

The SLD ToolShelf already renders the ordered canonical ToolDefinition sequence, compact icon-only buttons, canonical icon-provider artwork, keyboard shortcut, description, active-tool state and UIActionRouter-derived enabled state. Its accessible description included the engineering category, but the visible tooltip/status tip omitted it. In compact mode the icon alone can be ambiguous until the engineer opens the tool's tooltip.

## Correction

- Added the existing ToolDefinition category to the visible tooltip.
- The status tip inherits the complete tooltip.
- Preserved display name, first shortcut, description, accessible description, icon provider, ordering, activation route, mode policy and action enablement.
- No new category registry, callback, toolbar, panel or state authority introduced.

## Verification boundary

Source fetch-back only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, icon-artwork, screenshot comparison or engineering acceptance checks were run. Actual symbol artwork, hover legibility and visual parity remain pending.
