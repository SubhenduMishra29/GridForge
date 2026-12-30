# WB-30 — Reconcile View panel coverage against the current canonical branch

Date: 2026-12-30  
Contribution: Madhuri PR #2183  
Scope: Moving-baseline reconciliation for Tool Shelf and Elements discoverability.

## Finding

PR #2183 re-fetched the #2022 continuation branch and confirmed that native View → Panels contains both `view.toggle_tool_shelf` and `view.toggle_elements`. This is correct. However, its proposed disposition says PR #2181 remains open and unmerged. That statement became stale: the two actions from #2181 were selectively integrated into the canonical branch, the audit and Modification_Register entry were retained, and PR #2181 was then closed without wholesale merge.

The canonical source still contains both menu entries after subsequent WB-28 and WB-29 commits. The source-level reconciliation therefore confirms the integrated state; it does not justify another menu edit.

## Disposition

- Retain the existing View → Panels entries and canonical UIActionRouter ownership.
- Treat PR #2181 as selectively integrated and closed, not open.
- Do not replay or duplicate the two action insertions.
- Retain WB-27 as the implementation/audit record and this WB-30 as the moving-baseline reconciliation.
- Keep Engineering Reports coverage recorded separately as WB-28.

## Verification boundary

Static source fetch-back only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, keyboard/accessibility, workspace-switching, hide/restore, preference-persistence or engineering acceptance checks were run. Interactive acceptance remains pending.
