# GridForge — Application Messages, Dialogs, Popups and Auxiliary Interaction Audit

**Audit ID:** AUX-UI-01  
**Date opened:** 2026-12-28  
**Working branch:** `balance/engineering-workbench-continuation-2026-12-25`  
**Baseline:** GridForge #2022 continuation  
**Status:** AUDIT IN PROGRESS — SOURCE INSPECTION ONLY

## Purpose and scope

Audit every user-facing interaction that helps an engineer operate GridForge: message boxes, dialogs, confirmation prompts, file pickers, context menus, command palette, menus, tooltips, status notifications, progress/busy indicators, validation surfaces, diagnostic navigation, and auxiliary windows/panels. Assess trigger, preconditions, content, choices, default/cancel semantics, state/data-loss consequences, validation, recovery, focus, keyboard and screen-reader behaviour, duplication, and consistency across workspaces.

A source implementation is not evidence of rendered or accessible runtime behaviour. GUI acceptance remains open.

## Source baseline inspected

- `main.py`: project open/save/Save As, clone/fork, revision comparison, commit failures, workspace placeholders and command palette invocation.
- `ui/main_window.py`: mode menus, navigation toolbar, project command toolbar, contextual actions, utility rail, accessible names/descriptions and status label.
- `ui/plugins/menu_plugin.py`: menu/action composition and tooltip/status-tip propagation.
- `ui/plugins/shell_plugin.py`: project search and validation notification summary.
- `ui/plugins/status_plugin.py`: status-field ownership and transient-message service.
- `ui/control/control_surface_host.py`: Study result, comparison and engineering report export/generation.
- `ui/panels/study_cases_panel.py`: Study result export, archive-integrity status, run/cancel lifecycle and terminal feedback.
- `ui/panels/messages_panel.py`: searchable/filterable project diagnostics and navigation.
- `ui/panels/voltage_transformer_secondary_circuit_panel.py`: PT/CVT circuit deletion confirmation.
- `ui/editors/library/drawing_manager_dialog.py`: Drawing Register search/details, DWG export entry, source navigation and record removal.
- `ui/canvas/graphics_view.py`: Simple Wire replacement and PT/CVT primary configuration dialogs; ambiguous-terminal chooser; SLD canvas context menu.
- `ui/sld/items/sld_connection_item.py`: route bend/reset context menu.
- `ui/protection/protection_workspace.py`: Protection Function Authoring dialog and inspector actions.
- `ui/control/control_workspace.py`: Control diagnostics, execution report, feedback and canvas navigation controls.
- `ui/core/qt.py`: central Qt widget export boundary.

## Current inventory and findings

| Surface | Source evidence | Initial assessment | Status |
|---|---|---|---|
| Project open/save/Save As | `main.py` | Native file pickers exist; suffix/filter, overwrite, invalid destination, cancellation and failure recovery need full trace. | OPEN |
| Clone/fork | `main.py` | Saved-project and clean-workspace preconditions; raw exception text in critical dialog; modal success notice. | OPEN |
| Revision comparison/merge | `main.py` | Selection dialog and validation/activation callback; cancellation, stale revision and merge failure UX need tracing. | OPEN |
| Network commit | `main.py` | Async commit failures use modal critical boxes; technical details and stale completion paths need consistent diagnostic treatment. | OPEN |
| Study result/report export | `ui/control/control_surface_host.py`, `ui/panels/study_cases_panel.py` | Several repeated modal notices for missing configuration, invalid selection, success and raw exception failures; atomic temp-file publication exists in host paths. | OPEN |
| Study execution/cancel | `ui/panels/study_cases_panel.py` | Queued state and cancellation request are shown; terminal status is placed in button text/tooltip. Need durable, announced, selection-independent completion feedback and cancellation-race semantics. | OPEN |
| Archive integrity | `ui/panels/study_cases_panel.py` | Inline status differentiates missing, empty, partial and verified archives; invalid-record detail is tooltip-only. | OPEN |
| Drawing Manager | `ui/editors/library/drawing_manager_dialog.py` | Strong scope/provenance detail, governed Approved/As Built removal protection, confirmation explains register record removal does not delete artifact. Export is fail-closed when not configured. | POSITIVE PATTERN; ACCEPTANCE OPEN |
| PT/CVT circuit deletion | `ui/panels/voltage_transformer_secondary_circuit_panel.py` | Strong explicit scope/retention warning, Application validation statement, No default and accessible button labels; stale scope is checked again after confirmation. | POSITIVE PATTERN; ACCEPTANCE OPEN |
| SLD wire replacement / PT-CVT setup | `ui/canvas/graphics_view.py` | Explicit OK/Cancel semantics and accessibility metadata; inspect field validation, invalid focus, initial focus and all cancellation paths. | OPEN |
| Ambiguous terminal chooser | `ui/canvas/graphics_view.py` | Lists equipment/terminal identity and tooltips; Escape/cancel safely aborts pointer action. Keyboard discoverability and screen-reader announcements need review. | OPEN |
| SLD canvas context menu | `ui/canvas/graphics_view.py` | Canonical action router supplies enabled state; accessibility names/descriptions and contextual reason text are not consistently established in this menu. | OPEN |
| Route-edit context menu | `ui/sld/items/sld_connection_item.py` | Add/remove/reset operations are scoped to engineer-owned routes; no explicit accessibility metadata or confirmation for reset was observed in inspected range. | OPEN |
| Command Palette | `ui/dialogs/command_palette.py` | Search, Up/Down/Enter/Escape, accessible labels and disabled-action reasons exist. Verify dispatch failure, focus restoration, equipment ambiguity and no-result guidance. | POSITIVE PATTERN; ACCEPTANCE OPEN |
| Project search | `ui/plugins/shell_plugin.py` | Missing access/no match use modal information boxes; successful search selects the first match and then opens a modal list of matches. Review multi-match choice and avoid unnecessary interruption. | OPEN |
| Messages/diagnostics | `ui/panels/messages_panel.py` | Search, severity/stream/source filters, diagnostic selection context and navigation feedback exist. Verify severity announcements, stale target, empty/error states and source-specific actions. | OPEN |
| Protection Function Authoring | `ui/protection/protection_workspace.py` | Accessible labels, explicit create/cancel descriptions, focus policies, tab order and missing-input gating exist. Inspect per-field validation, compatibility explanation, failure and focus restoration. | POSITIVE PATTERN; ACCEPTANCE OPEN |
| Status service | `ui/plugins/status_plugin.py` | Defines status-field ownership and transient status message responsibility. Need trace all publishers, expiry, priority, persistence and accessibility announcement. | OPEN |
| Menus/toolbars/tooltips | `ui/plugins/menu_plugin.py`, `ui/main_window.py` | Shared action descriptions propagate into tooltips/status tips and many controls have accessible metadata. Context menus and auxiliary controls remain uneven. | OPEN |
| Control execution diagnostics | `ui/control/control_workspace.py` | Structured diagnostic list and locate action exist; inspect failed/queued/cancelled operation lifecycle and status announcement. | OPEN |

## Confirmed concerns to reconcile

1. Several failure paths pass raw `str(exc)` into QMessageBox critical/warning content. Provide a user-facing explanation and safe next action, with technical detail available separately and without leaking unnecessary internals.
2. Routine success and unconfigured-feature states repeatedly use modal information boxes. Prefer status/inline feedback for routine outcomes; reserve modal prompts for decisions requiring a response.
3. Study terminal status is mainly reflected in button text and tooltip; feedback should remain visible and be announced even after selection/workspace changes.
4. Project search selects the first match and then displays a modal summary; multi-match selection should be an explicit navigation choice, not an implicit first-result selection followed by interruption.
5. SLD canvas and route context menus need a consistent accessible title, action descriptions, keyboard semantics and state explanation.
6. File picker workflows need consistent suffix/filter rules, overwrite confirmation, invalid-path handling, cancellation semantics and atomic-write guarantees.
7. Progress and cancellation need coverage beyond Study execution: large imports/exports, project operations, report generation, CAD workflows and other asynchronous work.
8. Focus restoration, initial focus, default buttons, Escape semantics, validation focus and screen-reader announcements must be audited as complete workflows, not inferred from accessible names alone.

## Interaction contract proposed for the audit

- Routine success: non-blocking status/notification with operation identity.
- Field validation: inline message adjacent to the field; focus the first invalid field; preserve entered values.
- Engineering validation: severity, affected equipment/terminal/document, rule or diagnostic identity, consequence and permitted next action.
- Destructive operation: precise scope, dependencies and retained/deleted artifacts; safe default is Cancel/No.
- Unsaved work: Save / Discard / Cancel; no implicit data loss.
- Recoverable failure: concise explanation, corrective action and retry path; preserve selection/input.
- Critical failure: concise summary plus expandable/copyable technical diagnostic and correlation identity.
- Long-running work: visible stage/progress, safe cancellation semantics, terminal state and persistent result record.
- Unavailable capability: disabled action or inline prerequisite explanation; do not present it as an operation that can run.
- Dialog closure: consistent Enter/Escape/window-close behaviour and focus returned to the invoking control.
- Context menu: only relevant actions, canonical enabled-state authority, accessible labels and clear keyboard traversal.

## Remaining audit passes

1. Exhaustively enumerate all dialog/message/menu/status/tooltip/progress call sites across source, including indirect helpers and plugin-created widgets.
2. Trace project lifecycle and file dialogs end-to-end.
3. Trace SLD insertion, editing, deletion, reconnection, route editing and engineering validation.
4. Trace Control Ladder/FBD editing, execution and diagnostics.
5. Trace Protection authoring, mapping, commissioning and analytical workflows.
6. Trace Studies, transient runs, archive, comparison, reports and exports.
7. Trace Libraries, CAD/Drawing Manager, equipment editors, preferences, Getting Started and auxiliary tools.
8. Consolidate interaction contracts and identify exact code corrections.
9. Perform authorized GUI, keyboard, accessibility and workflow acceptance.

## Verification boundary

This audit is based on source inspection of the #2022 continuation branch. No tests, imports, compilation, CI/workflows, startup, runtime or GUI checks were performed. No source implementation is marked runtime-accepted by this artifact.


## Pass 2 — Project/document lifecycle, recovery and notification surfaces (2026-12-28)

### High-priority finding: SLD document close dismissal can fall through to destructive discard

**Source:** `main.py::_close_sld_document()` (current inspected range around lines 2770–2806).

When a dirty SLD document is closed, the prompt offers Save / Don't Save / Cancel and sets Save as the default. After `box.exec()`, the code checks Cancel explicitly, then selects Save only if `clickedButton() is save_button`; every other result is treated as `decision = "discard"`. A dismissal that returns without a clicked button (notably a window-close path) therefore falls through to discarding the dirty document. The project-level transition prompt does not have this fallback: it maps all unrecognized outcomes to `ProjectTransitionDecision.CANCEL`.

**Priority:** CRITICAL data-loss risk; source correction required before GUI acceptance. The document-close decision must explicitly map Save and Don't Save, and map every other outcome (including no clicked button) to Cancel. Preserve the existing safe Save default and accessible button descriptions. Runtime confirmation of Escape/window-close behavior remains unperformed.

### Additional pass-2 findings

- `main.py::project_transition_decision()` has a safer fallback: only Save and Discard are accepted; all other dialog results become Cancel. Keep this pattern.
- `main.py::project_close_failure_handler()` displays the exception object directly after stating that the active project remains open. Replace raw exception disclosure with a concise operation-specific explanation and controlled technical details.
- `ui/plugins/status_plugin.py::set_message()` calls `QStatusBar.showMessage(text)` without an explicit timeout or managed priority/queue. The API exposes `clear_message()`, but no lifetime/priority contract is evident in the inspected source. Audit message persistence, replacement and announcement so transient messages neither vanish too quickly nor remain indefinitely.
- `ui/panels/messages_panel.py` connects both `itemClicked` and `itemActivated` to diagnostic navigation while also providing an explicit “Navigate to selected diagnostic” button. Single-click therefore navigates immediately rather than merely selecting/reviewing context; clarify and standardize the interaction so the explicit action is meaningful and keyboard use is predictable.
- `ui/dialogs/recovery_artifact_manager.py` correctly separates diagnostic recovery artifacts from project recovery, makes discard and retention cleanup explicit, defaults destructive confirmations to No, rechecks retention preview and preserves unreadable artifacts. However, the dialog and its controls have no explicit accessible names/descriptions or focus sequence in the inspected source; error text also exposes exception class/message.
- `ui/plugins/dwg_export_dialog.py` collects project identity and drawing metadata and restricts issue status to Preliminary/For Review, but its fields/buttons have no explicit accessible metadata/focus sequence in the inspected source. `_submit()` treats any non-raising callback return as success and accepts the dialog; `DrawingManagerDialog.start_export()` then reports completion based on `dialog.exec()`. The workflow result contract must be inspected to ensure a structured failure cannot be presented as a completed export.
- `ui/dialogs/project_merge_head_selection.py` provides baseline/incoming selectors, validation and a detached comparison sandbox, but its selectors/status/actions have no explicit accessible metadata/focus sequence in the inspected source; comparison errors are rendered inline using raw exception text. Merge sandbox cancellation/apply outcome and cleanup need further review.
- `ui/workspace/engineering_workspace_tabs.py` generally uses inline detail/status for archive inspection and comparison prerequisites rather than modal interruption. Preserve this approach; inspect exceptions and focus transitions for all result/archive actions.

**Pass-2 status:** source findings recorded; no code correction or runtime acceptance performed.


## Pass 3 — Discipline-specific editors and status surfaces (2026-12-28)

### Source observations

- **CT secondary measurement-channel editor** (`ui/panels/ct_secondary_channel_editor.py`): field-level accessible names/descriptions, explicit producer and timestamp-domain requirements, project/document scope fencing and inline status outcomes exist. Errors are displayed as raw exception text in the status label; inspect field-level error association/focus and confirm create/update/delete success feedback is persistent and unambiguous.
- **CT transient model editor** (`ui/panels/ct_transient_model_editor.py`): accessible editor/status metadata and inline validation/project-scope feedback exist. Verify invalid excitation-curve field identification, retained edits after rejection, removal confirmation policy and status announcement.
- **Transformer configuration editor** (`ui/panels/transformer_configuration_editor.py`): staged edits are explicitly separated from Apply and Discard; field/group accessibility metadata and engineering-specific hints exist. Discard restores the authoritative projection without a confirmation prompt; this may be acceptable because edits are staged and not yet submitted, but the UI must make that boundary unmistakable. Structured JSON/matrix validation currently reports through a status label; ensure the first invalid field/cell is identified and focused.
- **Phase-domain conductor editor** (`ui/phase_domain/phase_domain_conductor_panel.py`): workflow tabs, field descriptions and per-node/per-segment validation status are present. Check whether invalid candidate messages map to exact controls and whether selection changes can abandon staged values without an explicit discard decision.
- **Protection measurement-binding editor** (`ui/protection/protection_measurement_binding_editor.py`): accessible field names, commissioning evidence, explicit required-field status and project activation checks are present. Continue review of validation-to-field mapping, commissioning refusal detail, and Apply/Discard lifecycle.
- **Control Inspector and Control workspace** (`ui/control/control_inspector.py`, `ui/control/control_workspace.py`): accessible editor controls and structured diagnostics exist; scheduler Start/Pause/Resume/Stop and manual-cycle failures use `ControlStatusBar` status text. `ControlStatusBar` (`ui/control/control_status_bar.py`) creates project/status labels without explicit accessible names/descriptions, unlike the shared shell and several other discipline panels. Control scheduler status is a separate local channel from StatusPlugin; clarify ownership, severity, persistence and whether critical outcomes are also retained in Messages.
- **FBD workspace** (`ui/control/fbd/fbd_workspace_view.py`): initial search returned no direct dialog/accessibility matches. It still needs component-by-component inspection of node/connection properties, inline validation, selection/context actions and keyboard feedback; absence of dialog APIs is not evidence of complete usability.

### Cross-cutting concern

GridForge currently mixes modal QMessageBox feedback, workspace-local QLabel status, button text/tooltips, Messages/diagnostic rows and QStatusBar transient messages. The audit must establish a single severity and persistence contract while allowing discipline-owned details. Important operation failures should be retained in Messages with project/activation provenance rather than existing only in a transient or local label.

**Pass-3 status:** inventory expanded; no production source changed; no tests/imports/compilation/CI/workflows/startup/runtime/GUI checks.


## Pass 2 correction — SLD document-close fail-safe (2026-12-28)

**Source correction applied:** main.py::_close_sld_document() now maps only the explicit Save button to save and only the explicit Don't Save button to discard. Cancel, Escape, window-close and any unrecognized/no-click outcome return without closing the document. The Save default remains unchanged. This removes the previously identified fall-through from a dismissed dialog to destructive discard.

**Verification:** GitHub source fetch-back only. No tests, imports, compilation, CI/workflows, startup, runtime or GUI checks were performed. Escape/window-close behavior and the complete document-close engineer journey remain pending authorized GUI acceptance.


## Pass 5 implementation follow-through — 2026-12-28

**FBD variable input retention corrected:** `FBDWorkspaceView._add_variable_clicked()` now clears the variable name and initial-value fields only when `_execute(UpsertFBDVariable(...))` returns True. The existing `_execute()` method returns False for Application rejection and exceptions, so failed submissions retain the engineer's entered data. This reuses the already-established success-gated node-creation pattern.

**FBD accessibility metadata added:** the page selector/name, block type/instance/configuration, selected-node fields, connection endpoint selectors, connection selector, variable table/fields/scope/owner and shared status label now have explicit accessible names and descriptions. The shared status label wraps its text and identifies its role.

**Protection physical-wiring navigation corrected:** `ProtectionWorkspace._locate_selected_wiring()` now reports a recoverable inline message when no eligible selection/navigator exists, catches navigator exceptions instead of allowing them to escape the button handler, preserves the technical exception in the status tooltip, and clears stale diagnostic tooltip text after success. Physical-wiring and dependency-baseline status labels now have accessible names; the physical-wiring status wraps text.

**Verification:** source fetch-back only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, keyboard or screen-reader checks were run. FBD field focus behavior, Messages integration for diagnostics and Protection navigation acceptance remain open.
