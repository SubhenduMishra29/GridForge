# WB-06 — Native menu state synchronization

**Date:** 2026-12-30  
**Canonical baseline:** PR #2022 continuation head `24a59361c718d18aece1ffe17ca91fbbb3080267`.  
**Implementation branch:** `workbench/native-menu-state-sync-20261230`.

## Problem

The native menu plugin projected canonical action enabled/checked state during initial construction and after dispatch. Only the View → Panels submenu refreshed on opening. Other top-level menus and nested submenus could therefore display stale enabled/checked state after project lifecycle, workspace, selection, mode, or provider state changed elsewhere.

## Change

- Every top-level native menu now calls the existing `MenuPlugin.refresh_enabled_states()` when opened.
- Every nested submenu does the same when opened, including View panels and all other menu groups.
- The projection continues to read enabled and checked state from the canonical `UIActionRouter`; no menu-local state owner or command handler was added.
- The menu bar's accessible description now enumerates the exact 14-menu order: File, Edit, View, Project, Default, Rev Control, Library, Warehouse, Rules, Real-Time, Data-X, Tools, Window and Help.

## Explicit non-goals

This does not register missing domain providers or enable unavailable Default, Rules, Real-Time, Warehouse or Data-X commands. Those remain explicitly disabled rather than backed by placeholder handlers. The existing menu order, submenu hierarchy, shortcut routing and MainWindow-owned Modes menu remain unchanged.

## Verification

Changed source and register were fetched back from the implementation branch. No tests, imports, compilation, lint, CI/workflows, startup, runtime, GUI or accessibility checks were run. Engineering acceptance remains pending.
