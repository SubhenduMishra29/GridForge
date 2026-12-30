# WB-27 — View menu action coverage and panel-state synchronization

Date: 2026-12-30  
Canonical baseline: `ccd9dda17111e6e2cd7e2d9f3d02ce95695b3e5c` (PR #2022 head at final pre-edit fetch)  
Scope: Native View → Panels action discoverability and existing panel visibility authority.

## Finding

The action catalogue and Application composition already define and register six checkable panel actions: Explorer, Tool Shelf, Elements, Inspector, Messages/Diagnostics and Tool Settings. Their enablement is derived from the active workspace's realized region; their checked state is read from the owning editor through `ControlSurfaceHost.region_visibility()`. Menu opening refreshes checked/enabled state through the canonical UIActionRouter (WB-09).

The native View → Panels submenu exposed Explorer, SLD Layers, Equipment Browser, Inspector, Tool Settings and Messages, but omitted the already-routed Tool Shelf and Elements actions. This made two existing panel visibility capabilities undiscoverable from the native menu even though their canonical action definitions and handlers were present.

## Correction

- Added Tool Shelf and Elements to View → Panels using their existing action IDs.
- Preserved UIActionRouter as the sole dispatch, enablement and checked-state authority.
- Reused the existing workspace/region owner; introduced no menu-local callbacks, duplicate state, new region owner or alternate panel manager.
- Kept SLD Layers and Equipment Browser as explicit navigation/show actions, distinct from generic region toggles.

## Verification boundary

Static source inspection and source fetch-back only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, keyboard/accessibility, workspace switching, hide/restore, maximize/restore, preference persistence or engineering acceptance checks were run. Interactive acceptance remains pending.
