# WB-27 — View menu action coverage and panel-state synchronization

Date: 2026-12-30  
Contribution: Madhuri PR #2181  
Scope: Native View → Panels discoverability and existing panel visibility authority.

## Finding

The canonical action catalogue and Application composition already define and register checkable panel actions for Explorer, Tool Shelf, Elements, Inspector, Messages/Diagnostics and Tool Settings. Enablement resolves the active workspace's realized region; checked state reads the owning editor through `ControlSurfaceHost.region_visibility()`. Menu opening refreshes checked/enabled state through the canonical UIActionRouter.

The native View → Panels submenu exposed Explorer, SLD Layers, Equipment Browser, Inspector, Tool Settings and Messages, but omitted the already-routed Tool Shelf and Elements actions. This made two existing panel visibility capabilities undiscoverable from the native menu despite their existing canonical definitions and handlers.

## Correction

- Added Tool Shelf and Elements to View → Panels using their existing action IDs.
- Preserved UIActionRouter as the sole dispatch, enablement and checked-state authority.
- Reused the existing workspace/region owner; introduced no menu-local callbacks, duplicate state, new region owner or alternate panel manager.
- Kept SLD Layers and Equipment Browser as explicit navigation/show actions, distinct from generic region toggles.

## Verification boundary

Static source inspection and source fetch-back only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, keyboard/accessibility, workspace switching, hide/restore, maximize/restore, preference persistence or engineering acceptance checks were run. Interactive acceptance remains pending.
