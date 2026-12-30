# WB-22 — Window menu provider and workspace lifecycle audit

**Date:** 2026-12-30  
**Canonical source:** `SubhenduMishra29/GridForge`, PR #2022 continuation head `52a3b552b2237bd1e70fb79a4af0dcc0fb4a25fc`  
**Contribution branch:** `workbench/window-menu-provider-audit-20261230`  
**Scope:** Native Window menu, workspace navigation, panel visibility, editor maximize/restore, layout preference persistence and reset/arrangement ownership.

## Findings

1. **Workspace switching already has one canonical route.** The Project → Engineering Workspaces entries dispatch the existing `view.sld_workspace`, `view.control_workspace`, `view.protection_workspace` and `view.study_workspace` action IDs. `main.py` registers these through the existing workspace activation composition path. MainWindow's workspace navigation and the retained ShellPlugin compatibility IDs are existing consumers; do not add a second Window-menu workspace switcher or remove the compatibility routes during this audit.

2. **Panel visibility is owned by View → Panels.** The existing `view.toggle_explorer`, `view.toggle_inspector` and `view.toggle_messages` actions (plus the other editor-scoped region actions) are routed through UIActionRouter and resolve the active editor/region before toggling. Their enabled state is derived from project and active-workspace region availability. The Window → Workspace Panels entries are deliberately explanatory disabled entries pointing users to View → Panels. Enabling parallel Window panel actions would duplicate the same controls and risk two menu surfaces drifting out of sync.

3. **Editor maximize/restore is already functional under View.** `view.maximize_editor` routes to the composition-owned active-area toggle and the existing editor host's `set_area_maximized` operation. WorkspaceRealizer captures/restores maximized-area identity during realization rollback. It is not a separate native-window arrangement capability; do not rename it into or duplicate it as Arrange Windows.

4. **Workspace layout preferences have an existing owner.** WorkspaceController coordinates WorkspaceManager and WorkspaceRealizer, persists active workspace preferences, loads workspace-scoped preferences on activation, and safely resets a workspace to its canonical layout through `reset()`. WorkspacePreferenceStore validates per-workspace preference documents and persists region visibility and splitter sizes/proportions. These are presentation preferences, not engineering project defaults or a general multi-window layout manager.

5. **Window menu gaps are real provider gaps, not missing menu wiring.** No general window-arrangement provider or independent multi-window arrangement contract was established. The Window menu's Arrange Windows item should remain disabled. Reset Workspace Layout has a partial underlying capability in WorkspaceController.reset(), but no canonical UIActionRouter action/registered handler is exposed for a user-facing reset command in the inspected composition. Do not wire a menu-local callback or invent a second reset service. A future reset action should be registered through the canonical action catalog/router and composition root, call the existing WorkspaceController reset contract for the active workspace, and expose accurate availability/state.

## Disposition

- No production-code change is justified in this audit batch.
- Keep the Window → Workspace Panels explanatory entries disabled; View → Panels remains the sole panel visibility surface.
- Keep Arrange Windows disabled until a genuine window-arrangement provider and contract exist.
- Keep Reset Workspace Layout disabled until the existing controller reset capability is exposed through a canonical, discoverable action and its confirmation/availability semantics are defined.
- Do not duplicate workspace switching or maximize/restore actions under Window.
- Preserve the active discipline/editor, Edit/Study mode boundaries, workspace-scoped preferences, and the large uninterrupted SLD canvas.

## Verification boundary

Static source inspection and source/register fetch-back only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, keyboard/accessibility, restart/persistence interaction, multi-monitor or engineering acceptance checks were run. Existing source presence is not an interactive acceptance claim.
