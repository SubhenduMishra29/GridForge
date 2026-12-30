# WB-28 — View menu Reports navigation coverage

Date: 2026-12-30  
Canonical PR #2022 baseline: `ed6734665b0385fa3967a1a9a688b2dd008e248b`  
Scope: Discoverability of the existing Engineering Reports navigation route from the native menu bar.

## Finding

The canonical action catalogue defines `view.reports`; Application composition registers it to the existing Reports navigation path. That path activates the Study workspace, focuses its main area, refreshes the existing live/archive Study result projection, and focuses the Engineering Reports catalog (with the existing execution-catalog fallback). The action is enabled under the existing active-project gate. The persistent application chrome also exposes Reports navigation.

However, the native View menu did not include `view.reports` anywhere. Consequently the existing routed Reports destination was not discoverable from the native menu, despite its canonical action definition and handler.

## Correction

- Added **Engineering Reports** as a direct View menu action, adjacent to the Network Views group and editor maximize action.
- Reused `view.reports` and its existing UIActionRouter handler; no new callback, report registry, workspace owner or data path was introduced.
- Preserved the existing project-active enablement and Study workspace navigation behavior.

## Verification boundary

Static source inspection and fetch-back only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, project-switch, report refresh/export, keyboard/accessibility or engineering acceptance checks were run. Interactive acceptance remains pending.
