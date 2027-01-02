# WB-34 — Compact icon-led contextual engineering command row

Date: 2026-12-30  
Scope: Shared main-window contextual toolbar used by the active engineering workspace.

## Finding

The contextual toolbar already projected the canonical UIActionRouter action definitions, grouped SLD equipment actions by their existing engineering categories, exposed descriptions/shortcuts, and used the shared icon provider. However, its toolbar default was text-only, with a 14 px icon size and 30–33 px height. This made the second-row engineering command strip visually heavier and less compact than the supplied reference.

## Correction

- Changed the contextual toolbar default to icon-first, retaining per-action text-only fallback when no icon is available.
- Increased icon artwork from 14 px to 18 px while retaining a compact 32–36 px row.
- Added auto-raise presentation and a 28 px minimum target to each contextual tool button.
- Preserved existing category separators, active-workspace action filtering, tooltips/status tips, full accessible names/descriptions, keyboard focus/tab order, checkable state and canonical UIActionRouter dispatch.
- Did not add action IDs, handlers, icon registries, command ownership or a second toolbar.

## Verification boundary

Static source fetch-back only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, icon-artwork, visual comparison, keyboard, accessibility, cross-platform theme, workspace-switching or engineering acceptance checks were run. Actual visual parity remains pending.
