# WB-09 — Native menu state refresh contract

Date: 2026-12-30
Reconciled baseline: canonical PR #2022 continuation head `5ba87ad44a5756c077c7b5a13683f875b6970aca`.

## Finding

`MenuPlugin` routed leaf actions through `UIActionRouter`, and refreshed QAction enabled/checked state after dispatch. Menu-open refresh, however, was attached only to the `view.panels` submenu. Other menu entries could display stale availability after project transitions, mode/workspace changes or selection changes until another refresh occurred.

## Change

- Connect each owned top-level native menu's `aboutToShow` signal to the existing `refresh_enabled_states` method.
- Connect every nested submenu's `aboutToShow` signal to the same method; remove the View → Panels-only special case.
- Preserve the existing router-backed refresh, dispatch, check-state handling and ownership boundaries.
- Update the menu bar accessible description to enumerate File, Edit, View, Project, Default, Rev Control, Library, Warehouse, Rules, Real-Time, Data-X, Tools, Window and Help.

## Authority

No new command state, provider, callback registry or UI-local enablement policy was introduced. `UIActionRouter` remains the sole authority for action definitions, enabled/checked state and dispatch. MenuPlugin remains a presentation and routing adapter.

## Verification boundary

Source edits only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI or accessibility checks were run. Interactive synchronization and assistive-technology presentation remain unaccepted pending authorized verification.
