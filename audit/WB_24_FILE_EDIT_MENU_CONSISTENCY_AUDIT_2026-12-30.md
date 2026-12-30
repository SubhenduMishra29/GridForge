# WB-24 — File and Edit menu action consistency audit

**Date:** 2026-12-30  
**Canonical source:** `SubhenduMishra29/GridForge`, PR #2022 continuation head `b22e128c6228b48790b1319ad7bfe79f7d99b3c3`  
**Contribution branch:** `workbench/file-edit-menu-consistency-audit-20261230`  
**Scope:** Native File and Edit menu entries, action catalogue definitions, UIActionRouter registration/aliases, command handlers, enablement and discipline/mode guards.

## Findings

### File menu

- New Project, Open Project, Save Project, Save Project As, Close Project and Exit all have canonical action definitions in `surface_action_definitions()` and concrete handlers registered in the application composition root.
- Save, Save As and Close are enabled only while a project is active. New, Open and Exit retain application-level availability, allowing project creation/opening and application exit when no project is loaded.
- Save and Save As use the canonical project lifecycle handlers; Close routes through the existing close-project lifecycle. Exit delegates to the MainWindow close path, preserving the existing close/unsaved-workflow owner.
- The File menu does not introduce a second project lifecycle manager or bypass Application-owned persistence.
- Shortcuts are consistent between menu presentation and canonical definitions: Ctrl+N, Ctrl+O, Ctrl+S, Ctrl+Shift+S, Ctrl+W and Alt+F4.

### Edit menu

- Undo and Redo are compatibility aliases to the canonical document-scoped `undo` and `redo` actions. Their enabled state reflects the controller's corresponding history capability.
- Undo Project Change and Redo Project Change are distinct canonical project-history actions, not aliases to document undo/redo. Their enablement uses the project-history capability checks.
- Cut has a dedicated handler and requires a non-empty SLD selection that supports both copy and delete. Copy, Paste and Delete route through canonical selection/clipboard handlers; each is scoped to the SLD discipline and selection/clipboard availability.
- Select All, Rotate clockwise/counter-clockwise and Mirror horizontal/vertical have concrete handlers. Rotation and mirror availability is preflighted against the active SLD selection. SLD editing commands are disabled outside SLD and in Study Mode.
- The menu uses the catalogue's shortcut metadata for Undo, Redo, Cut, Copy, Paste, Delete, Select All and Rotate. SLD-scoped actions receive widget shortcut context so they do not compete with application-window shortcuts while another editor is active.
- The composition root retains compatibility aliases for legacy Edit IDs, while canonical action metadata remains owned by `action_catalog.py`. MenuPlugin requires and dispatches registered routes through UIActionRouter; it does not own editing behavior.

## Disposition

- File and Edit entries in the inspected scope are backed by canonical definitions and registered handlers; no missing route or duplicate provider was established.
- Preserve the distinction between document undo/redo and project undo/redo.
- Preserve SLD-only editing availability and Study Mode's no-base-model-mutation boundary.
- Keep the current lifecycle, clipboard, selection and transform owners; do not add menu-local handlers or a second command/history service.
- No production-code change is justified by this audit.

## Verification boundary

Static source inspection and source/register fetch-back only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, shortcut/key-focus, clipboard, lifecycle, save/reopen, undo/redo, or engineering acceptance checks were run. Source registration and static guards are not interactive acceptance.
