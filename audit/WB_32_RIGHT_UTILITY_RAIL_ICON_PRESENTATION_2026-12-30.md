# WB-32 — Right-side engineering utility rail native icon presentation

Date: 2026-12-30  
Scope: Right-side utility rail presentation in the shared Qt main window.

## Finding

The right utility rail already reused canonical UIActionRouter actions, per-workspace visibility, checked/enabled projections, the shared ToolIconAdapter and accessible action names. However, most navigation and panel actions had no domain ToolDefinition icon, so the rail fell back to short text labels and used a text-only toolbar. This differed from the supplied reference's narrow vertical icon palette.

## Correction

- Exposed Qt's QStyle through the existing ui.core.qt compatibility boundary.
- For actions without a domain-provided icon, use native Qt standard artwork for maximize, Explorer, Tool Shelf, Elements, Inspector, Messages and Tool Settings.
- Preserve ToolIconAdapter artwork whenever it supplies a non-null domain icon.
- Render the right rail icon-first with 22 px icons, 30 px auto-raise buttons and a 42–48 px rail width.
- Retain full action title, description, keyboard focus, checkable state, enabled state and canonical UIActionRouter dispatch.
- Retain compact text fallback for zoom and fit actions that have no mapped standard icon.

No new action IDs, handlers, state owners, panel manager or alternate action routing were introduced.

## Verification boundary

Source fetch-back only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, cross-platform theme/icon review, contrast, screen-reader, keyboard, workspace switching or visual acceptance checks were run. Actual icon legibility and visual parity remain pending.
