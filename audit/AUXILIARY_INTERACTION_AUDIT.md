# GridForge — Application Messages, Dialogs, Popups and Auxiliary Interaction Audit

**Audit ID:** AUX-UI-01  
**Date opened:** 2026-12-28  
**Working branch:** `balance/engineering-workbench-continuation-2026-12-25`  
**Baseline:** GridForge #2022 continuation  
**Status:** SOURCE AUDIT CONTINUES — WB-144 COMMON INTERACTION FOUNDATION SOURCE COMPLETE; GUI/ACCESSIBILITY ACCEPTANCE PENDING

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


## Pass 4 — Merge sandbox, DWG submission and command-dispatch feedback (2026-12-28)

### Project revision comparison and merge sandbox

**Sources:** `ui/dialogs/project_merge_head_selection.py`, `ui/dialogs/project_merge_sandbox.py`, `ui/dialogs/project_merge_sld_comparison.py`, and the `main.py` merge callback.

- The workflow is correctly detached: the comparison widget renders isolated read-only SLD snapshots; conflict decisions are explicit per path; generic blending is disabled with an engineering-safety explanation; the resolved candidate is validated before Application activation. Preserve these boundaries.
- The head-selection dialog prevents comparing a revision with itself and disables Compare when fewer than two revisions exist. It reports ancestor/change/conflict counts before opening the sandbox.
- The sandbox does not expose an accessible name/description or explicit focus order for the baseline/incoming decision controls, conflict list, detail view, status and Apply/Close actions in the inspected source. The head selectors and Compare/Close controls have the same gap. Add semantic names/descriptions and a deterministic keyboard sequence.
- The conflict list encodes conflict state and source choice primarily through coloured glyph/text. Ensure chosen source is exposed in accessible item text and not colour-only; current ✓ and explicit choice suffix are positive.
- `_apply_merge()` catches all exceptions and prints exception class/message into the status label. Preserve the fact that activation failed and the candidate remains unapplied, but replace uncontrolled raw exception disclosure with a concise user-facing failure and a controlled technical diagnostic.
- The head-selection dialog's comparison errors similarly expose raw exception text inline. Provide a clear next action (correct selection/reload history/inspect diagnostics) and keep the original selections intact.
- Comparison widget disposal occurs after the nested sandbox returns. Verify cleanup if sandbox construction or execution itself raises; use a guaranteed cleanup boundary if source review confirms a leak path.
- The actual merge callback in `main.py` validates the resolved candidate and calls `activate_project_merge()`; it currently returns normally on success and raises on failure. Thus the sandbox's success message is consistent with this specific callback, but the callback contract is implicit and should remain explicit if other callers are introduced.

### DWG export submission and Drawing Manager

**Sources:** `ui/plugins/dwg_export_dialog.py`, `plugins/dwg_export/workflow.py`, `ui/editors/library/drawing_manager_dialog.py`.

- The DWG export form calls `_on_export(request)` and accepts the dialog whenever the callback returns without raising. It does not inspect a returned result. The Drawing Manager then interprets Accepted as “DWG export workflow completed” and refreshes the register. The current callback contract is effectively exception-on-failure; make that contract explicit and enforce it, or require a typed success result before accepting. A future handler that returns a failure object without raising could be falsely reported as successful.
- The workflow itself is substantially stronger than the dialog feedback: it stages all requested drawings, refuses output collisions, verifies non-empty regular artifacts and digest/size, journals publication, and compensates incomplete publication. Preserve this transactional/recovery behavior.
- Failure feedback in the form is a modal warning containing raw exception text. Provide an operation-specific summary and a controlled technical-details path; do not lose the recovery journal identity or exact artifact paths needed for reconciliation.
- The Drawing Manager's register-removal confirmation is well scoped: it states that the artifact file is not deleted, defaults to No, and blocks generic removal of Approved/As Built records. Keep this exact register-versus-file distinction.
- Drawing Manager's action status and error paths are useful inline feedback, but raw exception strings are exposed in the status label. Normalize the user-facing message and retain actionable technical context separately.

### Command Palette and Getting Started dispatch

**Source:** `ui/dialogs/command_palette.py`.

- Search, Up/Down, Enter, Escape, disabled-action explanation and accessible search/result metadata form a good baseline.
- `_dispatch_item()` invokes the equipment-selection callback or canonical router dispatch directly, then accepts the dialog. There is no local failure presentation if either callback raises; an exception can escape the dialog event handler and leave the user without a recoverable explanation. Catch/report dispatch failures, preserve the query and selection, and keep the palette open for retry.
- `GettingStartedDialog._dispatch_and_close()` likewise closes only after dispatch returns, but does not explain a dispatch failure. Add inline/action-specific failure feedback and preserve the guide if the route cannot be completed.
- Confirm focus restoration to the invoking widget after palette dismissal and screen-reader announcement of refreshed/no-result/disabled states; source metadata alone does not establish runtime acceptance.

### Pass-4 status

Source findings recorded. No production source changed. No tests, imports, compilation, CI/workflows, startup, runtime, GUI or accessibility checks were run.


## Pass 5 — Control FBD authoring and Protection Inspector feedback (2026-12-28)

### Control FBD authoring surface

**Sources:** `ui/control/fbd/fbd_workspace_view.py`, `ui/control/fbd/fbd_canvas.py`.

- The FBD workspace uses one local status label for project state, command outcomes, validation and canvas refresh. The inspected FBD view does not assign accessible names/descriptions to that status surface or its numerous authoring controls (page selector, block type/configuration, node/port selectors, variable fields and action buttons). This is a significant gap relative to the more fully labelled Control Inspector and Protection authoring surfaces.
- The status label receives raw exception text from generic command execution and most authoring handlers. Normalize user-facing explanations, identify the affected FBD page/node/variable/connection, and preserve technical details in a diagnostic record.
- **Confirmed input-loss defect:** `_execute()` returns a boolean indicating command success. In `_add_variable_clicked()`, the caller ignores that return value and clears the variable name and initial-value fields immediately after calling `_execute(UpsertFBDVariable(...))`. A rejected/failed Application command therefore erases the user's entered values even though no variable was committed. Clear those fields only when `_execute()` returns True; retain the data on failure.
- Other FBD authoring paths provide a useful contrast: node creation clears its fields only when `_execute()` returns True. Preserve this success-gated pattern consistently.
- Type-mismatch connection feedback is clear and domain-specific; variable parsing identifies IEC type constraints. Improve the path from validation failure to the exact field/port and focus it for correction.
- `fbd_canvas.py` attaches routing failures to connection tooltips. Confirm that a tooltip alone is sufficient for a persistent engineering diagnostic; route-blocking errors should also be discoverable in Messages/Inspector without requiring hover.
- No FBD confirmation dialogs were observed for page/node/connection/variable removal in inspected handlers. Determine whether these are intentionally reversible through canonical undo/redo and whether dependent-object consequences are shown before destructive removal; do not add modal prompts without checking transaction/undo semantics.

### Protection Inspector cross-workspace navigation

**Source:** `ui/protection/protection_workspace.py`.

- Protection Function Authoring is a positive accessibility pattern: dialog and field labels/descriptions, strong focus policy, explicit tab order, and disabled Create when required compatible channels are missing.
- Several Protection Inspector status surfaces are labelled and staged settings explicitly describe Apply/Discard semantics.
- `_review_selected_measurement_bindings()` catches navigation exceptions and reports them inline. In contrast, `_locate_selected_wiring()` calls the instrumentation navigator directly without a local exception boundary. A stale/missing target or navigator failure can escape the button handler instead of becoming recoverable feedback. Bring the two navigation paths under a consistent failure/reporting contract.
- Endpoint reconciliation errors and measurement-binding navigation errors include exception type/message in user-visible labels/list entries. Provide concise actionable text and preserve the technical cause in Messages/diagnostics.
- The Protection Inspector includes several status labels but not all have explicit accessible names/descriptions in the inspected constructor (notably editor, dependency-baseline and physical-wiring status labels). Complete the status announcement contract.
- The explicit Apply/Discard staged-edit boundary is positive and should remain; no discard confirmation is required solely for unsubmitted staged values if the UI continues to clearly label them as uncommitted.

### Pass-5 status

Source findings recorded. No production source changed. No tests, imports, compilation, CI/workflows, startup, runtime, GUI or accessibility checks were run.


## Pass 6 — Studies execution, cancellation, archive and transient playback (2026-12-28)

### Study execution lifecycle and progress feedback

**Sources:** `ui/panels/study_cases_panel.py`, `ui/controllers/study_case_controller.py`, `ui/panels/study_inspector.py`.

- Study Case authoring and result/archive controls have extensive accessible names/descriptions and explicit focus order. Study Inspector also exposes lifecycle, freshness, validation, convergence, numerical result and provenance surfaces. Preserve this baseline.
- `_start_run()` invokes the run handler before establishing its Future/polling state and has no local exception boundary. A synchronous submission failure can escape the UI click handler without restoring controls or showing a local explanation. Catch submission failures, preserve selected case/form state, and report a retryable failure.
- `_cancel_active_study()` disables Cancel before invoking the cancellation handler, but has no local exception boundary. A handler exception can leave Cancel disabled and leave the engineer without a status explanation. Restore a safe control state and report cancellation-request failure; do not claim cancellation until the service confirms its terminal state.
- Future completion is polled on a 100 ms Qt timer and maps completed/cancelled/failed to button labels. This is a minimal progress indication rather than a durable execution-status surface: terminal text is attached to the Run button and may disappear when labels are reset/rebound. Ensure lifecycle status is also exposed in the Study Inspector/Results and Messages with run identity and terminal state.
- Future exceptions are sent to the configured async error handler and also placed verbatim in the Run button tooltip. Keep detailed exception data in diagnostics; present a concise, actionable status in the workspace.
- The Cancel control is correctly labelled as a request, and its text changes to “Cancellation Requested” only when the handler confirms request acceptance. Keep this distinction between request acceptance and terminal cancellation.

### Archive verification, selection and comparison

**Source:** `ui/panels/study_cases_panel.py`.

- Archive verification distinguishes missing, empty, partial and verified archives; partial integrity details are available through a tooltip. This is a strong semantic distinction and must be retained.
- Verification failure is shown as `Archive verification unavailable: {error}` and the raw error is also placed in a tooltip. Provide concise user-facing state plus structured record-level diagnostics; include a clear recovery action where possible.
- Archive selection is preserved across filtering when the record remains visible; when filtered out, export is disabled and the selection handler is cleared. This is a positive stale-selection safeguard.
- Comparison is enabled only for exactly two selected archive records, which is a clear interaction contract. However `_compare_selected_archives()` directly invokes its handler without a local exception boundary; add retryable feedback and preserve the two selected records on failure.
- The export file dialog cancellation is a no-op, correctly avoiding a false success. But `_export_selected_result()` shows raw exception text in a modal warning and provides no non-modal success/status feedback after the handler returns. Normalize errors and report successful export with the chosen path in the shared status/notification surface.
- Archive item provenance is detailed in tooltips, but ensure equivalent information is accessible without hover (selected record Inspector/details already appears to be the intended route; verify the complete Reports composition).

### Transient result playback

**Source:** `ui/panels/transient_result_view.py`.

- Playback is correctly restricted to completed, current, non-historical full-source trajectories. Archived/historical and bounded display projections remain read-only and are not incorrectly playable. Keep this engineering safety boundary.
- Play/pause/stop/step/seek/rate handlers catch selected RuntimeError/ValueError/IndexError paths, but most failures silently stop or clear playback. The view then displays “Playback unavailable” in some paths, but does not consistently identify the reason or expose it to Messages. Provide a concise persistent playback status and preserve the selected result/context.
- Playback timer is explicitly stopped when the result is cleared/replaced/closed; sessions are invalidated when context is replaced. This lifecycle cleanup is positive and must remain.
- The chart is described as read-only and keyboard navigation is routed through event list and playback controls. Verify actual chart accessibility/keyboard behaviour only in the authorized GUI acceptance phase; source metadata is not proof of screen-reader support.
- Event timeline, solver-quality samples, discontinuity timeline and boundary comparisons expose substantial provenance and engineering detail. Ensure the selected event/boundary failure states remain visible without hover and that navigation errors have consistent feedback.

### Pass-6 status

Source findings recorded. No production source changed. No tests, imports, compilation, CI/workflows, startup, runtime, GUI or accessibility checks were run.


## Pass 7 — Report contracts, status-message lifecycle and engineering schedule export (2026-12-28)

### Application report document/package contracts

**Sources:** `core/application/report_document.py`, `core/application/report_package.py`, `core/application/study_result_export.py`.

- The report document is immutable, versioned and provenance-bound. Section status explicitly distinguishes available, empty, partial and unavailable; canonical JSON rejects unsupported/non-finite values. Preserve these semantic states rather than rendering every missing discipline as an empty report.
- Cross-discipline package construction checks project identity, activation generation, source identity and revision compatibility, and records missing disciplines as a partial package. Study lineage requires exact execution/archive identity and saved-at provenance for archived results. These are important engineering evidence safeguards.
- The package layer is a data contract, not a user-facing report workflow. The source pass did not identify a complete Reports UI/controller path that owns preview, generation progress, export destination, cancellation, stale-source warning, or success/failure feedback. Trace the Application report facade and workspace composition before proposing new UI; do not duplicate report assembly in UI.
- Study result export writes a complete payload before replacing the destination, which is a positive atomicity boundary. Continue to preserve the no-rerun/export-read-model contract and live-versus-archived provenance.

### Global status-message lifecycle

**Source:** `ui/plugins/status_plugin.py`.

- StatusPlugin correctly composes presentation fields while leaving QStatusBar lifetime to QMainWindow. It also subscribes to authoritative project/application state and rejects stale project activation events; preserve this ownership and stale-event protection.
- `show_transient_status()` calls `QStatusBar.showMessage(text)` without an explicit timeout. Qt's default timeout is zero, so a message can remain until replaced or explicitly cleared. The API name promises transient feedback but does not define duration, priority, queueing or replacement policy. Add a documented duration/severity contract (or rename it persistent) and prevent routine status from overwriting an important warning/error before it is acknowledged.
- StatusPlugin exposes `clear_message()` but the inspected API has no corresponding message ownership/token or priority arbitration. A caller can clear another operation's message; define ownership or centralize message arbitration.
- The global bar has project, validation, workspace, tool, selection and coordinates fields. Discipline-specific status widgets (e.g. ControlStatusBar and ProtectionStatusPanel) still use separate local labels. Define which messages belong in global status versus discipline status versus Messages/diagnostics, and ensure important failures are persistent and navigable rather than transient-only.

### Instrumentation wiring schedule export

**Source:** `ui/panels/instrumentation_wiring_schedule_export_panel.py`.

- Export validates every CSV name/header, requires the completeness report, stages all files in the destination, refuses collisions rather than overwriting, and rolls back partial publication. Preserve this all-or-none export guarantee.
- Failure path writes raw exception class/message into the visible status label and then repeats the same text in a modal warning. This leaks low-level path/OS details as the only explanation and duplicates feedback. Use a concise actionable summary in the panel and a controlled technical diagnostic with destination/failed filename context.
- Success path writes the full file list/path in the panel and then repeats a modal information dialog. The panel is already persistent and provides the path, so the modal success interruption is redundant; prefer non-modal status with an accessible summary and an explicit Open Folder action if needed.
- Cancellation of the directory chooser is a no-op, correctly avoiding false success. The export button remains enabled during the synchronous export and there is no progress/cancel surface; if exports become long-running, move execution to a managed task with progress and cancellation semantics while preserving transactional publication.
- The panel itself has accessible name/description, but the status label and export button do not receive explicit accessible names/descriptions in the inspected constructor. Add them and announce completion/failure changes through an accessible status role.

### Protection status surface

**Source:** `ui/protection/protection_workbench_status.py`.

- ProtectionDiagnosticsPanel has strong accessible metadata, project-scoped diagnostics and exact-target navigation. ProtectionStatusPanel, by contrast, builds a plain summary QLabel without accessible name/description or explicit status role. It also surfaces raw exception class/message. Align its metadata and user-facing/technical diagnostic split with the diagnostics panel.

### Pass-7 status

Source findings recorded. No production source changed. No tests, imports, compilation, CI/workflows, startup, runtime, GUI or accessibility checks were run.


## Pass 2 correction — SLD document-close fail-safe (2026-12-28)

**Source correction applied:** main.py::_close_sld_document() now maps only the explicit Save button to save and only the explicit Don't Save button to discard. Cancel, Escape, window-close and any unrecognized/no-click outcome return without closing the document. The Save default remains unchanged. This removes the previously identified fall-through from a dismissed dialog to destructive discard.

**Verification:** GitHub source fetch-back only. No tests, imports, compilation, CI/workflows, startup, runtime or GUI checks were performed. Escape/window-close behavior and the complete document-close engineer journey remain pending authorized GUI acceptance.


## Pass 5 implementation follow-through — 2026-12-28

**FBD variable input retention corrected:** `FBDWorkspaceView._add_variable_clicked()` now clears the variable name and initial-value fields only when `_execute(UpsertFBDVariable(...))` returns True. The existing `_execute()` method returns False for Application rejection and exceptions, so failed submissions retain the engineer's entered data. This reuses the already-established success-gated node-creation pattern.

**FBD accessibility metadata added:** the page selector/name, block type/instance/configuration, selected-node fields, connection endpoint selectors, connection selector, variable table/fields/scope/owner and shared status label now have explicit accessible names and descriptions. The shared status label wraps its text and identifies its role.

**Protection physical-wiring navigation corrected:** `ProtectionWorkspace._locate_selected_wiring()` now reports a recoverable inline message when no eligible selection/navigator exists, catches navigator exceptions instead of allowing them to escape the button handler, preserves the technical exception in the status tooltip, and clears stale diagnostic tooltip text after success. Physical-wiring and dependency-baseline status labels now have accessible names; the physical-wiring status wraps text.

**Verification:** source fetch-back only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, keyboard or screen-reader checks were run. FBD field focus behavior, Messages integration for diagnostics and Protection navigation acceptance remain open.

## Pass 6 — Studies execution, cancellation, archive and transient playback (2026-12-28)

### Study execution lifecycle and progress feedback

**Sources:** `ui/panels/study_cases_panel.py`, `ui/controllers/study_case_controller.py`, `ui/panels/study_inspector.py`.

- Study Case authoring and result/archive controls have extensive accessible names/descriptions and explicit focus order. Study Inspector also exposes lifecycle, freshness, validation, convergence, numerical result and provenance surfaces. Preserve this baseline.
- `_start_run()` invokes the run handler before establishing its Future/polling state and has no local exception boundary. A synchronous submission failure can escape the UI click handler without restoring controls or showing a local explanation. Catch submission failures, preserve selected case/form state, and report a retryable failure.
- `_cancel_active_study()` disables Cancel before invoking the cancellation handler, but has no local exception boundary. A handler exception can leave Cancel disabled and leave the engineer without a status explanation. Restore a safe control state and report cancellation-request failure; do not claim cancellation until the service confirms its terminal state.
- Future completion is polled on a 100 ms Qt timer and maps completed/cancelled/failed to button labels. This is a minimal progress indication rather than a durable execution-status surface: terminal text is attached to the Run button and may disappear when labels are reset/rebound. Ensure lifecycle status is also exposed in the Study Inspector/Results and Messages with run identity and terminal state.
- Future exceptions are sent to the configured async error handler and also placed verbatim in the Run button tooltip. Keep detailed exception data in diagnostics; present a concise, actionable status in the workspace.
- The Cancel control is correctly labelled as a request, and its text changes to “Cancellation Requested” only when the handler confirms request acceptance. Keep this distinction between request acceptance and terminal cancellation.

### Archive verification, selection and comparison

**Source:** `ui/panels/study_cases_panel.py`.

- Archive verification distinguishes missing, empty, partial and verified archives; partial integrity details are available through a tooltip. This is a strong semantic distinction and must be retained.
- Verification failure is shown as `Archive verification unavailable: {error}` and the raw error is also placed in a tooltip. Provide concise user-facing state plus structured record-level diagnostics; include a clear recovery action where possible.
- Archive selection is preserved across filtering when the record remains visible; when filtered out, export is disabled and the selection handler is cleared. This is a positive stale-selection safeguard.
- Comparison is enabled only for exactly two selected archive records, which is a clear interaction contract. However `_compare_selected_archives()` directly invokes its handler without a local exception boundary; add retryable feedback and preserve the two selected records on failure.
- The export file dialog cancellation is a no-op, correctly avoiding a false success. But `_export_selected_result()` shows raw exception text in a modal warning and provides no non-modal success/status feedback after the handler returns. Normalize errors and report successful export with the chosen path in the shared status/notification surface.
- Archive item provenance is detailed in tooltips, but ensure equivalent information is accessible without hover (selected record Inspector/details already appears to be the intended route; verify the complete Reports composition).

### Transient result playback

**Source:** `ui/panels/transient_result_view.py`.

- Playback is correctly restricted to completed, current, non-historical full-source trajectories. Archived/historical and bounded display projections remain read-only and are not incorrectly playable. Keep this engineering safety boundary.
- Play/pause/stop/step/seek/rate handlers catch selected RuntimeError/ValueError/IndexError paths, but most failures silently stop or clear playback. The view then displays “Playback unavailable” in some paths, but does not consistently identify the reason or expose it to Messages. Provide a concise persistent playback status and preserve the selected result/context.
- Playback timer is explicitly stopped when the result is cleared/replaced/closed; sessions are invalidated when context is replaced. This lifecycle cleanup is positive and must remain.
- The chart is described as read-only and keyboard navigation is routed through event list and playback controls. Verify actual chart accessibility/keyboard behaviour only in the authorized GUI acceptance phase; source metadata is not proof of screen-reader support.
- Event timeline, solver-quality samples, discontinuity timeline and boundary comparisons expose substantial provenance and engineering detail. Ensure the selected event/boundary failure states remain visible without hover and that navigation errors have consistent feedback.

### Pass-6 status

Source findings recorded. No production source changed. No tests, imports, compilation, CI/workflows, startup, runtime, GUI or accessibility checks were run.


## Pass 7 — Report contracts, status-message lifecycle and engineering schedule export (2026-12-28)

### Application report document/package contracts

**Sources:** `core/application/report_document.py`, `core/application/report_package.py`, `core/application/study_result_export.py`.

- The report document is immutable, versioned and provenance-bound. Section status explicitly distinguishes available, empty, partial and unavailable; canonical JSON rejects unsupported/non-finite values. Preserve these semantic states rather than rendering every missing discipline as an empty report.
- Cross-discipline package construction checks project identity, activation generation, source identity and revision compatibility, and records missing disciplines as a partial package. Study lineage requires exact execution/archive identity and saved-at provenance for archived results. These are important engineering evidence safeguards.
- The package layer is a data contract, not a user-facing report workflow. The source pass did not identify a complete Reports UI/controller path that owns preview, generation progress, export destination, cancellation, stale-source warning, or success/failure feedback. Trace the Application report facade and workspace composition before proposing new UI; do not duplicate report assembly in UI.
- Study result export writes a complete payload before replacing the destination, which is a positive atomicity boundary. Continue to preserve the no-rerun/export-read-model contract and live-versus-archived provenance.

### Global status-message lifecycle

**Source:** `ui/plugins/status_plugin.py`.

- StatusPlugin correctly composes presentation fields while leaving QStatusBar lifetime to QMainWindow. It also subscribes to authoritative project/application state and rejects stale project activation events; preserve this ownership and stale-event protection.
- `show_transient_status()` calls `QStatusBar.showMessage(text)` without an explicit timeout. Qt's default timeout is zero, so a message can remain until replaced or explicitly cleared. The API name promises transient feedback but does not define duration, priority, queueing or replacement policy. Add a documented duration/severity contract (or rename it persistent) and prevent routine status from overwriting an important warning/error before it is acknowledged.
- StatusPlugin exposes `clear_message()` but the inspected API has no corresponding message ownership/token or priority arbitration. A caller can clear another operation's message; define ownership or centralize message arbitration.
- The global bar has project, validation, workspace, tool, selection and coordinates fields. Discipline-specific status widgets (e.g. ControlStatusBar and ProtectionStatusPanel) still use separate local labels. Define which messages belong in global status versus discipline status versus Messages/diagnostics, and ensure important failures are persistent and navigable rather than transient-only.

### Instrumentation wiring schedule export

**Source:** `ui/panels/instrumentation_wiring_schedule_export_panel.py`.

- Export validates every CSV name/header, requires the completeness report, stages all files in the destination, refuses collisions rather than overwriting, and rolls back partial publication. Preserve this all-or-none export guarantee.
- Failure path writes raw exception class/message into the visible status label and then repeats the same text in a modal warning. This leaks low-level path/OS details as the only explanation and duplicates feedback. Use a concise actionable summary in the panel and a controlled technical diagnostic with destination/failed filename context.
- Success path writes the full file list/path in the panel and then repeats a modal information dialog. The panel is already persistent and provides the path, so the modal success interruption is redundant; prefer non-modal status with an accessible summary and an explicit Open Folder action if needed.
- Cancellation of the directory chooser is a no-op, correctly avoiding false success. The export button remains enabled during the synchronous export and there is no progress/cancel surface; if exports become long-running, move execution to a managed task with progress and cancellation semantics while preserving transactional publication.
- The panel itself has accessible name/description, but the status label and export button do not receive explicit accessible names/descriptions in the inspected constructor. Add them and announce completion/failure changes through an accessible status role.

### Protection status surface

**Source:** `ui/protection/protection_workbench_status.py`.

- ProtectionDiagnosticsPanel has strong accessible metadata, project-scoped diagnostics and exact-target navigation. ProtectionStatusPanel, by contrast, builds a plain summary QLabel without accessible name/description or explicit status role. It also surfaces raw exception class/message. Align its metadata and user-facing/technical diagnostic split with the diagnostics panel.

### Pass-7 status

Source findings recorded. No production source changed. No tests, imports, compilation, CI/workflows, startup, runtime, GUI or accessibility checks were run.


## Pass 8 — shared Study and Protection status feedback (2027-01-02)

**Source corrections applied:**
- Study Cases now exposes a persistent accessible execution-status label. Run submission and cancellation handler exceptions are contained; cancellation remains explicitly a request until StudyService reports its terminal state. Failed submission retains the selected case and does not enter a false running state.
- Future failure and terminal state are reflected in persistent status. Archive comparison and result export failures use recoverable inline feedback; successful export reports its destination without a modal success interruption.
- ProtectionStatusPanel now exposes accessible name/description and a status role. Visible failure text is actionable; technical exception details remain in the tooltip.
- StatusPlugin transient status messages now use a documented 5-second default timeout, with duration_ms=0 reserved for intentionally persistent messages.

**Still open:** status-message priority/ownership arbitration; instrumentation wiring export duplicate/raw modal feedback and accessible status announcement; Reports preview/generation/progress/cancel/export lifecycle; transient playback failure visibility and Messages routing; cross-workspace diagnostic navigation; keyboard-only and screen-reader acceptance.

**Verification:** exact source fetch-back only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, keyboard or screen-reader checks were run.

## Pass 9 — Instrumentation export and transient playback feedback (2027-01-02)

- Instrumentation schedule export status and action controls now have explicit accessible metadata. Error feedback is inline and actionable; technical details are in the tooltip. Success is persistent in the panel and no longer repeats a modal information dialog. The all-or-none staged publication and refusal to overwrite remain unchanged.
- Transient playback failures across start, pause, stop, step, seek, rate change and timer advance now stop the playback session and report an actionable persistent status with technical detail in the tooltip. The selected result is retained; failure does not silently erase result context.
- Source fetch-back only. No tests/imports/compilation/CI/startup/runtime/GUI/keyboard/screen-reader/numerical checks were run.
- Still open: status message ownership/priority, Reports preview/generation/progress/cancel/export lifecycle, cross-workspace diagnostic routing, and actual accessibility/GUI acceptance.


## Pass 10 — Engineering Reports preview, generation and export lifecycle (2027-01-02)

**Earlier finding correction:** the 2026-12-28/31 note that no complete Reports UI/controller path had been located is superseded by the traced existing `ReportsWorkspaceView` + `ControlSurfaceHost` + Application report facade. The current gap was not absence of a report path, but incomplete user-facing lifecycle feedback/preview and duplicate modal reporting.

**Source corrections:**
- Added an accessible persistent Reports operation-status surface and read-only selected-document preview for discipline/title, project/activation, source identity/revision, section status, record counts and diagnostics.
- Catalog read failures now remain distinguishable from an empty/populated catalog and expose technical detail without treating a failed refresh as successful.
- Guarded SLD/Study generation, individual report export and four-discipline package actions. Handler failures report through the persistent status surface; generation refreshes the catalog once on success.
- Host export reports cancellation, atomic publication failure and exact successful destination through the Reports status surface. Removed duplicate modal error/success notices from the engineering-report-specific host methods; same-directory staging and atomic replacement remain intact.
- Added accessible action names/descriptions for report generation/export/package controls.

**Remaining:** synchronous generation/export has no true progress/cancel contract; no stale-source-vs-active-revision warning; report pagination/print/PDF not implemented; package incompatibility remains Application validation and needs clear typed UI projection; full archive/comparison and Protection Breaker-current/Zone + TCC tolerance report integration remain open. Keyboard/screen-reader and GUI acceptance pending.

**Verification:** exact source fetch-back only; no tests/imports/compilation/CI/startup/runtime/GUI/keyboard/screen-reader/numerical checks.


## WB-146 — Protection report evidence surface (2027-01-02)
- Reports now have a dedicated Zone/Breaker-duty section sourced from the active project's detached Protection configuration snapshot. Missing configuration is unavailable; a valid empty collection is empty.
- The section labels the snapshot as current active configuration rather than cycle evidence and retains Study/evidence identities plus project/activation/topology match flags. Report UI presentation and accessibility acceptance remain pending.


## WB-147 — TCC tolerance report action (2027-01-02)
- Application can publish a durable immutable TCC coordination report from an exact Protection Study-bound snapshot. Provider operating bands and source evidence are retained; absent bands remain explicitly not provided.
- Superseded: TCC calculation service composition was already present in `core/application/bootstrap.py`; the missing interaction was the explicit report-catalog publication action. WB-147 adds that action. Keyboard/screen-reader and save/reopen acceptance remain pending.


2027-01-02 | WB-147 TCC tolerance evidence report persistence — source fetch-back correction
- Exported `build_tcc_coordination_report` from the public `core.application` package alongside the other report builders.
- The report document is published into the existing EngineeringReportDocument catalog, which is already part of project persistence; it uses discipline `protection`, so the existing Protection report package selection remains the intended inclusion path. Package rendering/serialization and save/reopen have not been exercised.
- TCC calculation service composition and the explicit UI save action remain open. No tests/imports/compilation/CI/runtime/GUI/numerical/accessibility checks.


2027-01-02 | WB-147 TCC service-composition and engineer save-action correction
- **Supersedes the earlier WB-147 source-fetch-back correction:** `core/application/bootstrap.py` already composes `TCCDeviceConfigurationService`, `TCCCalculationApplicationService`, `TCCCoordinationApplicationService`, the Application-owned TCC provider registry, Breaker timing evidence service, command handlers, project activation/deactivation, and project package save/restore. The earlier statement that TCC calculation service composition was absent was incorrect.
- Added an accessible Protection Coordination action, **Save commissioned TCC report to Engineering Reports**. It publishes only the exact current, completed, evidence-eligible Protection Study-bound commissioned snapshots already calculated and displayed by the panel, through `Application.build_tcc_coordination_report`; it refuses stale project scopes and reports per-study publication failures.
- Publication enters the existing immutable Application report catalog. Project save persists catalog documents through the existing project package lifecycle; the UI explicitly instructs the engineer to save the project after publication. No parallel TCC store was introduced.
- **Superseded by WB-148:** package parser and historical report export source gaps are closed; project package save/load/activation restore already exists and is traced. Close/reopen and package round-trip acceptance remains pending; keyboard/screen-reader and full engineer journey acceptance remain pending. Source fetch-back only; no tests/imports/compilation/CI/workflows/startup/runtime/GUI/numerical checks.


2027-01-02 | WB-148 report package round-trip and historical Protection report lifecycle
- Added strict `EngineeringReportPackage.from_dict()` / `from_json()` round-trip support. Parsing rejects duplicate JSON object members and non-finite constants; the parser rehydrates immutable report documents, rebuilds the package and verifies the exact canonical payload, four-discipline coverage, compatibility metadata, document count, lineage and deterministic package digest. No schema version change.
- Corrected a real close/reopen export defect: persisted report documents deliberately retain their original `activation_generation`; after reopening, single-report export previously attempted to republish the old snapshot and failed the current-generation guard. Export now requires the exact immutable document already present in the active project's catalog and same project identity, but does not republish or rewrite historical provenance.
- Corrected package export after reopen using the same rule. Documents must be exact catalog snapshots for the active project; the package builder still requires a common original activation generation and compatible engineering revision basis. It does not combine different activation generations or rebind old evidence to the current session.
- Reports preview now labels historical activation snapshots as historical and explicitly says their original provenance is preserved. Package selection is disabled with guidance when project, activation or engineering revision bases differ.
- **Persistence trace confirmed in source:** Application save snapshots the active project's catalog; `ProjectPersistenceService.save` writes canonical `engineering_reports` records; load rehydrates via `EngineeringReportDocument.from_dict`, validates project identity and duplicate documents; project activation restores the immutable catalog. Project transition SAVE/DISCARD/CANCEL remains the existing gate. No second report store or project schema bump introduced.
- **Protection journey:** commissioned TCC snapshots → Protection Coordination save action → Application report builder → immutable report catalog → project package save → project load/activation restore → Reports catalog preview/export/package. Historical reports remain evidence snapshots and are never re-commissioned or rebound. Cross-discipline package requires one common historical activation/revision basis.
- **Contribution scan:** WB-136 PR #2256 and typed Zone feeder-root PR #2258 remain separate open/unmerged contributions from Madhuri's fork; #2256 is relevant to future Protection Zone evidence completeness but is not silently merged in this report/persistence tranche. New WB-142 PRs #2273/#2274, A3.27 PR #2270 and Madhuri staging PR #2226 are also open/unmerged; WB-115 #2218 is test-only and no tests were run. Preserve their histories for the next contribution reconciliation pass.
- **Status:** package serialization and historical report export source gaps CLOSED; project package save/load/activation restore source path already present and traced; end-to-end close/reopen and package round-trip acceptance PENDING because explicitly prohibited checks were not run. No tests/imports/compilation/CI/workflows/startup/runtime/GUI/numerical/accessibility checks.


2027-01-02 | WB-149 Protection report evidence integrity reconciliation
- Reconciled WB-136 PR #2256 against the active #2022 branch. The scenario snapshot, directional relay and Protection Study source files are byte-identical between the contribution head and #2022. The active branch already has the typed Zone evidence records, exact terminal Breaker duty contract, commissioning preparation, persistence mapping and expanded Protection Zone UI. Other fork files differ and are not to be copied wholesale over the more advanced #2022 source. PR #2256 remains open/unmerged; its fork history is preserved.
- Reconciled PR #2258: its proposed `EndpointReference` is a competing type. #2022 already uses Core `TopologyEndpointReference` for feeder-root topology identity, serializes it in Protection Zone configuration, and validates topology membership. Do not introduce a parallel endpoint type. PR #2258 remains open/unmerged; history preserved.
- Corrected the Protection report projection: evidence is no longer marked scoped solely because its project/activation/topology fields match the stored Zone. ANSI 67 evidence now requires complete Study/scenario/evidence identity, sealed Study-scenario timestamp domain, exact phase/polarization pair, channel/reference identities, phasor/angle fields, valid/unblocked decision state and current pickup/operate/trip provenance. Breaker duty requires exact FROM/TO terminal role, A/B/C conductor identities and phase-current records, symmetrical-RMS basis, ratings and Study/scenario identity. Time grading receives equivalent Study/scenario and primary/backup completeness checks.
- Zone evidence is scoped only when the evidence topology matches the Zone AND the Zone topology matches the Protection report source revision. Directional grading relationships are cross-referenced to actual primary and backup ANSI 67 operating evidence for the same scenario and direction. Mixed Study IDs, missing trip-target Breaker evidence, incomplete commissioned-zone evidence and stale topology make the report section PARTIAL and carry explicit reasons; no evidence is inferred or recalculated.
- The existing section ID `protection_zones_and_breaker_duty` and report schema version are unchanged. The report now explicitly identifies Zone, ANSI 67 and Study-backed Breaker interrupting-duty content.
- **Acceptance remains pending:** source fetch-back only. No tests/imports/compilation/CI/workflows/startup/runtime/GUI/numerical/accessibility or engineering checks were run.
 

## Pass 11 — Status-message ownership and priority arbitration (2027-01-02)

**Source correction applied:** `ui/plugins/status_plugin.py` now gives each status message an explicit owner and bounded priority (informational, success, warning, error). Lower-priority messages cannot replace an active higher-priority message; equal-priority messages use latest-wins replacement. Timed messages release arbitration ownership on expiry. Persistent messages remain until the matching owner clears them or an equal/higher-priority message replaces them. Owner-qualified clearing prevents one operation from clearing another operation's message. The no-owner clear remains as a documented legacy administrative operation.

**Architecture boundary:** this remains presentation-only in the existing StatusPlugin and QStatusBar. It does not create a second event bus, notification store or application-state authority. Durable engineering diagnostics still belong in owning workspace surfaces and Messages.

**Remaining:** migrate status publishers from the legacy default owner/priority to stable operation owners and explicit severity; audit direct QStatusBar.showMessage/clearMessage calls and local discipline status surfaces; ensure persistent warnings/errors have a visible recovery/navigation path. No caller is claimed to have migrated solely because the API now supports ownership.

**Verification:** exact source fetch-back only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, keyboard or screen-reader checks were run.


## Pass 12 — WB-144 shared workbench interaction source closeout (2027-01-02)

### Status ownership, severity and lifecycle
- Completed the StatusPlugin owner/priority contract: informational, success, warning and error levels; lower-priority replacement is rejected; equal-priority replacement is latest-wins; timed expiry releases ownership; persistent messages require owner clear or equal/higher-priority replacement.
- Owner-qualified clear prevents unrelated operations from clearing another operation's message. Technical failure detail is retained in the status-bar tooltip while the visible message remains concise.
- Migrated the canonical Controller and shell publishers to stable owners and explicit priorities. Targeted diagnostics and recoverable tool failures publish as warnings; routine tool feedback remains informational. Workspace projection reconciliation uses a persistent error owner and clears only its own message.
- Removed direct shell QStatusBar publication/clearing from main.py; in the inspected source, QStatusBar message presentation is centralized in StatusPlugin. Timer ownership is stopped and cleared during plugin initialization rollback and shutdown.

### Diagnostics and navigation interaction
- Messages single-click now selects/reviews context only; explicit Navigate and item activation perform navigation. This prevents unexpected workspace changes during simple review.
- The existing project/activation-fenced DiagnosticNavigationRouter remains the shared SLD/Control/Protection route boundary; canonical discipline resolvers retain exact target ownership and stale/foreign targets fail closed.
- Project search no longer selects the first result implicitly. Multiple matches require an explicit accessible result choice; cancellation leaves selection unchanged.
- Ambiguous-terminal chooser, SLD canvas context menu and SLD route-edit context menu now expose accessible descriptions, keyboard semantics and action guidance.

### Auxiliary interaction and recoverable failure feedback
- Control status/project state now have accessible metadata; Control operation failures retain technical details separately from concise status. Protection, FBD, CT secondary-channel/transient, transformer configuration, phase-domain and Protection measurement-binding surfaces now use concise actionable failure text with technical detail retained in tooltips or dedicated diagnostic records.
- Recovery Artifact Manager controls, catalogue/details and status now have accessible names/descriptions, deterministic focus order and inline recoverable failure feedback. Destructive No defaults and exact retention-preview recheck are preserved.
- DWG export metadata controls now have accessible names/descriptions and focus order. The dialog requires a non-empty existing output directory, accepts only exact ExportResult records matching project, destination and metadata, and does not accept the dialog on a missing/invalid result. Drawing Manager reports the exact published destination; duplicate modal success/failure notices are removed.
- Project revision selection and detached merge sandbox now expose accessible control/status metadata, explicit focus order, concise recoverable failures and technical detail tooltips. Comparison widget disposal is in a finally boundary.
- Shell project-close/SLD-close/Study/clone/commit/shutdown failures now show concise operation summaries with expandable technical details rather than raw exception text in the primary dialog.
- Drawing Manager scope/action failures and local editor failures use concise summaries with technical details retained separately.

### Disposition
- WB-144 common workbench interaction source: COMPLETE — ACCEPTANCE PENDING.
- SH-07/SH-08/SH-10 cross-workspace diagnostic, Messages and keyboard/accessibility source foundations remain source-complete as previously recorded. Actual GUI journeys, keyboard-only traversal, screen-reader announcements/reading order, focus restoration and failure-path acceptance remain deferred.
- The broader AUX-UI-01 audit remains open for project/file-picker lifecycle and other interaction surfaces outside this WB-144 common-foundation closeout. WB-145 retains Studies/transient/Reports-specific source gaps; they are not represented as WB-144 blockers.

Verification: GitHub source fetch-back and static source inspection only. No tests, imports, compilation, lint/type checks, CI/workflows, startup, runtime, GUI, keyboard, screen-reader, numerical or engineering acceptance checks were run.


## Pass 12 — Scoped SLD diagnostics and navigation activation preflight (2027-01-02)

**Source corrections applied:**
- Controller-targeted SLD diagnostics now capture the active SLD document ID, project ID and activation generation at publication. MessagesPanel stores that complete provenance with the target and enables navigation only when the complete scope exists. Legacy/unscoped diagnostic rows remain visible but deliberately non-actionable.
- Scoped SLD diagnostic navigation now enters the same project/activation-fenced DiagnosticNavigationRouter used by Control and Protection, then activates the exact originating document and resolves the exact current SLD target.
- The shell workspace activation boundary now verifies that the requested workspace actually became active. A failed/no-op activation raises a recoverable navigation failure instead of allowing a hidden workspace target to be selected.
- Corrected the inconsistent indentation at the shared-diagnostic composition boundary while touching the source, preserving the existing Control/Protection diagnostic sink and handlers.
- Static source reconciliation confirms the shared Messages panel remains the common route for SLD, Control and Protection; discipline resolvers retain ownership of exact target identity and stale-target preflight.

**Disposition:** WB-144 common workbench interaction source remains COMPLETE — ACCEPTANCE PENDING. This closes the last identified unscoped Controller-targeted SLD diagnostic path and strengthens the workspace-activation failure boundary. GUI, keyboard-only, screen-reader announcement/reading-order, focus restoration and integrated engineer-journey acceptance remain deferred until the complete source programme is finished.

**Verification:** exact GitHub source fetch-back and static source inspection only. No tests, imports, compilation, lint/type checks, CI/workflows, startup, runtime, GUI, keyboard, screen-reader, numerical or engineering acceptance checks were run.
