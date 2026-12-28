# PR #2092 — Selective Source Reconciliation Against the #2022 Integration Base

Date: 2026-12-28
Target: balance/engineering-workbench-continuation-2026-12-25
Recovery point: recovery/pre-pr-reconciliation-2026-12-28 at d915276a908791d824a69ab2998c5dbade463aa1
PR head: fork madhuri196mishra-cpu/GridForge, branch workbench/study-mode-enforcement-final-2026-12-28, SHA e5825c2ee64cbcd795e808ede0f8b125698031b6
Status: SOURCE PATCH REVIEW IN PROGRESS — NO PR #2092 SOURCE PATCHES APPLIED IN THIS PASS
Verification: GitHub metadata, changed-file list, source fetches and PR patch inspection only. No tests/imports/compilation/CI/startup/runtime/GUI/numerical checks.

## 1. Recovery point
Created recovery/pre-pr-reconciliation-2026-12-28 from exact integration head d915276a908791d824a69ab2998c5dbade463aa1. This preserves the pre-reconciliation state without rewriting or force-pushing the integration branch.

## 2. PR identity and divergence
PR #2092 head is hosted in the Madhuri fork, not the main repository. Its head SHA is e5825c2ee64cbcd795e808ede0f8b125698031b6. Its merge base with the integration branch is 9bea7d2dac830bcad6e752c555c007f2cc436c20; compare metadata reports 82 commits ahead and 36 behind the integration head. PR remains open/Draft; current mergeability is unknown. This is a cross-fork, stale-base contribution; wholesale merge or file replacement is not approved.

## 3. Changed-file inventory
PR #2092 changes 21 files.

Production/source (12):
- core/application/application.py
- main.py
- ui/canvas/sld_canvas_render_system.py
- ui/control/control_inspector.py
- ui/control/control_workspace.py
- ui/control/fbd/fbd_workspace_view.py
- ui/core/action_catalog.py
- ui/editors/study/study_editor.py
- ui/main_window.py
- ui/panels/study_cases_panel.py
- ui/plugins/menu_plugin.py
- ui/protection/protection_workspace.py

Product requirements, audit and registers (9):
- Engineer_Journey_Functional_Traceability_Register.md
- Modification_Register.txt
- audit/AUXILIARY_INTERACTION_AUDIT.md
- audit/MASTER_AUDIT_REGISTER.md
- audit/PHASE0_FUNCTION_OWNERSHIP_AND_ACTION_SURFACE_INVENTORY.md
- audit/PHASE1_MAIN_WINDOW_INFORMATION_ARCHITECTURE_BLUEPRINT.md
- audit/SLD_VISUALISATION_PROJECTION_DRAWING_WIRING_AUDIT_2026-12-28.md
- audit/WORKBENCH_PRODUCT_REQUIREMENTS_AND_PHASE0_PLAN.md
- audit/WORKBENCH_REMAINING_TASK_REGISTER.md

## 4. Source patch themes and reconciliation requirements

### Application mode authority and enforcement
Patch adds/extends scheduler-running/paused rejection on Study Mode transition; _require_study_mode() and Study Mode guards for Study Case create/update/submit/execute and Study evaluation; Edit Mode guards for live Control cycles, scheduler operations, Protection evaluation/field feedback, instrumentation tag allocation and phase-domain authoring. Reconcile against current Application implementation before applying. Retain one authoritative guard per public mutation boundary and defensive lower-level checks only where they close a real bypass. Ensure Study Mode cannot mutate base engineering revision and Edit Mode cannot author/run Study artifacts. Preserve lifecycle/recovery APIs that are not engineer-facing mutation routes.

### Composition root and mode projection
main.py patch stops active/paused Control scheduler before Study Mode; cancels SLD, Control and Protection transient interactions; propagates mode to Control, Protection and Study Editor projections; disables Study actions/tools in Edit Mode; removes duplicate workspace/panel action routes; applies initial mode to Study Editor; and fixes dirty SLD close so only explicit Save or Don't Save proceeds. Cancel/Escape/window-close/unknown result preserves the document. Preserve the dirty-close fix. Reconcile action IDs with current ActionCatalog/MainWindow ownership before deleting aliases; do not remove routes still used by shortcuts, command palette, plugins or navigation.

### SLD renderer recovery
ui/canvas/sld_canvas_render_system.py removes the previous realized connection route if a replacement route cannot be realized, avoiding stale geometry that no longer matches current endpoint/obstacle projection. Keep canonical connection identity and Core topology untouched. The same correction is present in PR #2093; integrate exactly once.

### Control and Study Inspector/workspace behavior
Mode-aware read-only behavior is added to Control Inspector, Control workspace and Study Case panel/editor; read-only inspection and result access remain; mutation controls are gated; transient operations are cancelled. Reconcile enable-state recomputation so refresh cannot accidentally re-enable mutation controls in Study Mode. Preserve safety cancellation actions.

### FBD and Protection usability/accessibility
FBD variable inputs are retained after failed Application commands and accessible names/descriptions are added. Protection wiring navigation gains recoverable local feedback and accessible status metadata. Keep messages actionable and do not expose raw exception text as the only feedback.

### Menu and action catalogue ownership
MenuPlugin reuses MainWindow's existing QMenuBar, avoids deleting host-owned menu state during shutdown, removes duplicate Workspaces/Tools catalogues and moves network/report entries into View/Studies. Reconcile with current MainWindow-owned Modes menu and canonical action catalogue; shutdown must remove only plugin-owned menus.

## 5. Integration decision
Do not merge PR #2092 wholesale while it is 36 commits behind and mergeability is unknown. Do not replace current files with fork snapshots. Apply source changes in small functional groups against latest integration files: Application authority; composition/mode projection; Inspector/Study/FBD/Protection; menu/action ownership; SLD renderer correction. Preserve current base file and apply only reviewed hunks. If a hunk does not match cleanly, stop and reconcile manually rather than forcing it.

Register/audit changes are append-only reconciliation work. Do not copy PR versions of Modification Register, Workbench Remaining Task Register, Master Audit Register or Engineer Journey register over newer canonical content. Merge unique findings into current files and retain existing history.

## 6. Current state and next operation
- Recovery branch created at exact pre-reconciliation head.
- PR #2092 fork identity, head SHA, merge base, 82-ahead/36-behind divergence and all 21 changed paths recorded.
- Source patch themes reviewed; 12 source files and nine register/audit/product files classified.
- No PR #2092 source changes applied in this pass; no PR status changed; no PR closed or merged.
- Next: compare current Application guards with PR Application patch and apply only missing, non-overlapping public-boundary guards. Then reconcile main.py mode propagation and dirty-SLD close behavior.

[2026-12-28 — PR #2092 source integration milestone] Application mode authority integrated in `core/application/application.py` commit `6c0c1a3775df68c5d434f414a511d134929add75`: added `_require_study_mode`, scheduler-transition protection, Study Mode guards for Study Case and Study execution paths, Edit Mode guards for Control/Protection/Instrumentation/phase-domain paths, and fetched back all 22 targeted method guards. Composition/mode projection and dirty-SLD-close safety integrated in `main.py` commit `965cc87a698f6b60fd186ddb559ad2f9d5ca868c`: stop running/paused Control scheduler before Study Mode; cancel SLD/Control/Protection transient interactions; project mode to Control, Protection and Study Editor; disable Study actions and Study Editor tools in Edit Mode; apply initial Study Editor mode; and preserve dirty SLD documents unless the user explicitly chooses Save or Don't Save. Kept existing workspace/panel action route registrations and enabled-state aliases pending full action-consumer audit; no routes removed in this pass. Fetch-back verification confirmed each intended main.py hunk. PR #2092 remains Draft/open and is not merged; no tests/imports/compilation/CI/startup/runtime/GUI/numerical checks performed.


[2026-12-28 — PR #2092 editor/workspace reconciliation] Selective mode-aware UI changes integrated and fetched back: `ui/control/control_inspector.py` commit `fec5b48ca350a57bd888e6dc078b67f84a558668` adds a persistent edit-state gate to Control mutation controls while retaining inspection; `ui/control/control_workspace.py` commit `c42fc12fe77d92505c8f33e6f7351c2c3a039a16` projects mode into the Control Inspector/toolbar and cancels transient Control work in Study Mode; `ui/editors/study/study_editor.py` commit `1dcf921f6cc93f9210d770d5965ea2a8996b7d21` gates Study tool shelf/settings by mode; `ui/panels/study_cases_panel.py` commit `dcf742267e59a35342e730b718f6d6109057f1f3` gates case authoring/edit/run actions while preserving result inspection/cancellation; `ui/control/fbd/fbd_workspace_view.py` commit `a77bc561d08d0c2ddc23781417262e494c2b9854` adds accessible names/descriptions and retains variable form inputs unless the Application command reports success; `ui/protection/protection_workspace.py` commit `84692c1e4e90ea617dc185327c05ea40770396bd` gates Protection editing, projects mode, cancels transient preview work and improves physical-wiring navigation feedback/status accessibility. All six files fetched back. No tests/imports/compilation/CI/startup/runtime/GUI/numerical checks performed; mode acceptance remains pending.


[2026-12-28 — PR #2092 menu/action ownership reconciliation] `ui/plugins/menu_plugin.py` integrated at commit `43545395bbc289676c14e789923a91f1c140bf38`: reuses MainWindow's existing QMenuBar; tracks only plugin-owned top-level menus; shutdown removes only those menus and preserves the host menu bar/Modes menu; removes duplicate Workspaces and auto-generated Tools menus; moves Network Topology/Map under View → Network Views and Reports under Studies. Fetch-back verified host ownership, safe shutdown and menu taxonomy. Deliberate compatibility deviation from PR: retained legacy workspace action definitions in `ui/core/action_catalog.py` and handlers in `main.py` because repository search found `ui/plugins/shell_plugin.py` still dispatches `view.sld_workspace`, `view.control_workspace`, `view.protection_workspace` and `view.study_workspace`. Removing those definitions/handlers without migrating that consumer would break its workspace switcher. Also did not apply PR's MainWindow Study submenu root-trigger hunk; child workspace actions already enter Study Mode through `_select_study_workspace`, so extra root-trigger behavior was not accepted without UI interaction evidence. MainWindow's broader mode/action consumers remain under review. No tests/imports/compilation/CI/startup/runtime/GUI checks performed.


[2026-12-28 — PR #2093 enhanced VIS-WIRE-01 reconciliation] The PR #2093 variant adds an essential retry safeguard beyond the overlapping #2092 change: after retiring the old realized route, clear `_render_signatures[connection_id]` so the next synchronization cannot reuse the obsolete signature and skip reconstruction. Integrated in `ui/canvas/sld_canvas_render_system.py` commit `754fe561ff48264f7c060ee4be807147362e693d`. #2093 also proposes SH-11 reference-matrix and remaining-task traceability entries; these are being reconciled append-only. PR #2093 remains open until the source and records are fetched back and the duplicate disposition is confirmed.


[2026-12-28 — PR #2093 disposition] All unique #2093 source behavior is integrated into the #2022 working branch, including the enhanced stale render-signature invalidation after ownership-aware route retirement. Its SH-11 matrix and remaining-task traceability entries were reconciled append-only and fetched back. PR #2093 was closed (not merged) after source/record verification; no contribution history was merged or rewritten. Runtime/GUI acceptance remains open.


[2026-12-28 — PR #2094 VIS-WIRE-02 integration] Integrated `ui/canvas/mouse_event_adapter.py` commit `f5e586a7a127105d9f712f729f7c8f6d62141726`. Simple Wire selection now has a fixed 6-DIP acquisition tolerance, inverse-transform-derived broad-phase scene query, and exact closest-route-point distance in viewport coordinates. Existing terminal/node priority and fail-closed equal-distance crossings remain. SH-11 reference matrix and remaining-task entries were reconciled append-only; source and records are source-fetch verified only. Zoom/rotation/high-DPI GUI acceptance remains open; no tests/imports/compilation/CI/startup/runtime/GUI/numerical checks performed.


[2026-12-28 — PR #2094 disposition] VIS-WIRE-02 source correction and its SH-11 reference-matrix/remaining-task traceability entries are integrated and fetched back on the #2022 working branch. PR #2094 was closed (not merged) after source/record verification; contribution history was not merged or rewritten. Zoom-level, transform and high-DPI interaction acceptance remains open.


[2026-12-28 — PR #2096 VIS-DRAW-03 integration] Integrated `ui/canvas/symbol_preview_item.py` commit `20eb0fd1aade7b417cce6db5ec0857ed24831ef5`. Preview text primitives now use the committed EquipmentItem local counter-reflection behavior for X-only and combined X+Y mirror states, preserving mirrored symbol geometry and readable labels. Canonical SymbolDefinition primitive data, preview transform, terminal anchors and endpoint identity remain unchanged. SH-11 reference matrix, Workbench Remaining Task Register and Workbench Facility Register were reconciled append-only. PR #2095 is an older duplicate of the same source correction; close it only after #2096 source and record fetch-back. Mirror/rotation visual acceptance remains open; no tests/imports/compilation/CI/startup/runtime/GUI/numerical checks performed.


[2026-12-28 — PR #2095/#2096 disposition] The final VIS-DRAW-03 mirrored preview-text correction from #2096 and all unique SH-11/Workbench register entries are integrated and fetched back on the #2022 working branch. PR #2096 was closed (not merged) after integration. PR #2095 was confirmed as an older duplicate of the same source correction and closed (not merged). No contribution histories were merged or rewritten. Visual mirror/rotation acceptance remains open.


[2026-12-28 — PR #2097 VIS-DRAW-05 integration] Integrated `ui/canvas/symbol_preview_item.py` commit `4f6cce7d8d737ca0614579388adc43eee320e8ed`. A shared `_bus_attachment_definition()` now neutralizes the creation state's orientation in local Bus geometry; both visible draft attachment markers and `snap_points()` use it, leaving the parent SymbolPreviewItem transform as the single orientation owner. Attachment count/cardinality and identity remain intact; committed BusItem/Core paths are unchanged. Updated the SH-11 reference matrix, Workbench Remaining Task Register, Workbench Facility Register and the equipment-transform/wire-attachment study. Source fetch-back only; cardinal orientation, span/cardinality, mirror/scale and wire endpoint visual acceptance remain open. No tests/imports/compilation/CI/startup/runtime/GUI/numerical checks performed.


[2026-12-28 — PR #2097 disposition] VIS-DRAW-05 draft Bus attachment transform correction and its SH-11/equipment-transform traceability updates are integrated and fetched back on the #2022 working branch. PR #2097 was closed (not merged) after source/record verification; contribution history was not merged or rewritten. Cardinal-orientation, attachment-index and wire endpoint visual acceptance remains open.


[2026-12-28 — PR #2092 audit/IA reconciliation] Added the Phase 0 function-ownership/action-surface inventory and Phase 1 main-window IA blueprint as separate audit artifacts. Reconciled the Edit/Study journey matrix and Application mutation-boundary audit into Engineer_Journey_Functional_Traceability_Register.md; appended the Study Mode, Phase 0/1 and native-menu ownership follow-through to the product requirements, remaining-task register and auxiliary-interaction audit; added the source corrections to Master Audit Register; updated the SLD visualization/wiring audit to reflect VIS-WIRE-01 source correction and its still-open failure-recovery acceptance. Added MainWindow Study Mode parent action so mode selection is independent of active workspace. Compatibility deviation retained: workspace action definitions/handlers remain because ShellPlugin still dispatches those IDs; duplicate menu exposure was removed, not the underlying compatibility routes. See the Phase 0 inventory reconciliation note. No tests/imports/compilation/CI/startup/runtime/GUI/keyboard/screen-reader/numerical checks performed.


[2026-12-28 — PR #2092 final selective reconciliation] Completed the source/audit pass on the #2022 working branch. Integrated Application Edit/Study mode guards and scheduler transition protection; main.py mode propagation, Study action gating, initial Study Editor/Study Case panel mode and explicit dirty-SLD Save/Don't Save safety; Control/Study/Protection mode-aware Inspector/workspace gates; FBD variable input retention/accessibility; Protection wiring-navigation recovery/accessibility; MainWindow Study Mode parent action; MenuPlugin host QMenuBar ownership/safe teardown and consolidated menu taxonomy; and SLD stale-route retirement. Reconciled Phase 0 function/action ownership inventory, Phase 1 MainWindow IA blueprint, product requirements, Engineer Journey traceability, auxiliary-interaction follow-through, Master Audit records, SLD visualisation/wiring audit, SH-11 matrix and remaining-task entries. Fetch-back verified the source and documentation changes. Deliberate compatibility exception: retained legacy workspace action IDs/handlers in ActionCatalog/main.py because `ui/plugins/shell_plugin.py` still dispatches them; removed duplicate menu exposure only. Also retained the workspace aliases in `_action_enabled` until that consumer is migrated. PR #2092 remains Draft/open until disposition is recorded. No tests/imports/compilation/CI/startup/runtime/GUI/keyboard/screen-reader/numerical checks performed; all visual/interaction and exhaustive bypass acceptance remains open.


[2026-12-28 — PR #2092 disposition] Selectively reconciled all unique reviewed source and audit contributions into the #2022 working branch and fetched back the resulting files. PR #2092 was closed (not merged) because its 82-ahead/36-behind cross-fork history was not safe for wholesale merge. The only deliberately un-applied changes are deletion of legacy workspace action definitions/handlers and the related `_action_enabled` aliases; they remain for the live `ui/plugins/shell_plugin.py` consumer and are documented as a compatibility dependency. No history was rewritten or force-pushed. Exhaustive plugin/shortcut mutation-bypass and visual acceptance remain open.
