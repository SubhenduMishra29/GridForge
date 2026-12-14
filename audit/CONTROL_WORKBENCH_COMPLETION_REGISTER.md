# Control Engineering Workbench Completion Register

**Repository:** `madhuri196mishra-cpu/GridForge`  
**Implementation branch:** `feature/control-workbench-completion`  
**Integrated workbench delivery target:** `SubhenduMishra29/GridForge` PR #1696, head branch `ui-rebuild/engineering-workbench-foundation`  
**Implementation slice:** Control Engineering Workbench components within the integrated Engineering Workbench delivered through PR #1696. SLD, Protection, Studies and shared shell integration are part of the same product workbench scope.

## 1. Branch and baseline integrity

- Branch created from Madhuri fork `main` at `9c84053affc8555beb905c84a57901846f2f0c8a`.
- At branch creation, fork main compared with authoritative main SHA `76539da18a5ad4098e88ebd2893e50825fe2e279` as **5 commits ahead and 29 commits behind**.
- The fork contains five fork-only commits. They must be preserved and reviewed; do not reset, force-push, or replace the branch.
- PR #1696 is currently based on `main` at `76539da18a5ad4098e88ebd2893e50825fe2e279` and uses head branch `ui-rebuild/engineering-workbench-foundation` in the Subhendu repository. Reconcile this feature branch with the current PR head, isolate unrelated fork-only commits, and contribute the Control slice into that PR head branch. Do not target main directly or create a separate product-delivery PR for Control.

## 2. Architecture invariants

- **Core** owns canonical Control engineering state and logic semantics; it remains independent of Qt.
- **Application** owns project lifecycle, immutable commands, transactions, execution, signal resolution, validation, events, read models and evidence.
- **UI** owns presentation and transient interaction only. No direct UI-to-Core mutation.
- Control documents/programs remain distinct from SLD documents. Cross-view links use canonical equipment, terminal, measurement-channel and signal identities; no duplicate engineering authority.
- Control execution is invoked only through the Application-owned execution boundary.
- Preserve one LogicEngine execution authority for the active LadderProgram. Do not introduce a parallel ladder evaluator.
- Preserve project identity, activation generation, revision, persistence and undo/redo boundaries.
- Shared workbench shell/navigation should be reused; do not create a parallel editor host, tool registry or action router.

## 3. Initial implementation slice — 2026-12-14

### Implemented in source; execution evidence pending

- `ControlWorkspace` now composes the existing `ControlToolbar` into its editor surface.
- The complete Control workspace widget is exposed to `ControlSurfaceHost`, so the toolbar is visible with the Ladder canvas rather than remaining an unattached widget class.
- Toolbar actions route through immutable Application commands:
  - Add Ladder Rung
  - Remove selected Ladder Rung
  - Remove selected Ladder component
  - Enable/Disable selected Ladder Rung
  - Move selected Ladder Rung Up
- Execute Cycle calls `Application.execute_control_cycle()`.
- Active-project absence disables Control toolbar actions; an attempted execution is fail-closed and reported in the Control status surface.
- Cycle feedback reports simulation time and executed, failed, invalid and blocked decision counts.
- Added Qt UI tests for editor-surface toolbar composition, fail-closed execution without an active project, dispatch of rung/component actions through immutable Application commands, and event-driven canvas/status refresh after Application commands.
- Updated `GF-MASTER-0097` to source-remediated / runtime-verification-deferred, not accepted.

### Evidence boundary

The implementation has been committed to this branch, but no test run, GUI session, interactive execution, persistence test or CI result is claimed here. The tests must be executed on the current branch before the slice can be accepted.

## 4. Full Control workbench scope

| Capability | Required outcome | Current disposition |
|---|---|---|
| Ladder Diagram (LD) | Complete graphical authoring, validation, execution, debugging and persistence | Existing foundation; full acceptance open |
| Function Block Diagram (FBD) | Native graphical function-block authoring, typed ports, wiring, validation and execution | Not established; study/implementation required |
| Continuous Function Chart (CFC) | Native continuous function-block network authoring and deterministic execution semantics | Not established; study/implementation required |
| Structured Text (ST) | Typed text editor, parser, diagnostics, semantic validation and controlled execution | Not established; study/implementation required |
| Sequential Function Chart (SFC) | Steps, transitions, actions, guards, sequencing and execution semantics | Not established; study/implementation required |
| C&I / instrumentation | Instrument tags, loops, signal schedules, source/destination identity, wiring references and cross-view navigation | Partial signal/instrumentation integration; complete discipline workflow open |
| Control execution | Engineer-facing run/step/reset/stop lifecycle, time-domain correctness, input snapshots, result inspection and failure handling | Execute Cycle first slice implemented; complete lifecycle open |
| Debugging | Live values, rung/block state, force policy if supported, breakpoints/step controls, event history and provenance | Open |
| Project lifecycle | Save/reopen, schema migration, revision binding, undo/redo and activation rollback | Open for end-to-end acceptance |
| Standards integrity | Approved editions, clause-level traceability, exact applicability, versioned rules, fail-closed verification and evidence | Open; strict requirement |
| Cross-view consistency | Canonical SLD equipment and MeasurementChannel identities, signal consumer links and Protection references | Partial foundation; full acceptance open |

The language/diagram list is a product-scope target, not a claim that every IEC 61131 language is already implemented or that each is mandatory for every project. Product support and standards applicability must be explicitly decided and versioned.

## 5. Strict standards and compliance requirement

- Maintain an approved Standards Register with issuing authority, identifier, title, edition, amendments/corrigenda, publication status, jurisdiction and applicability.
- Use authoritative or licensed standards sources. Preserve technical meaning and do not paraphrase normative requirements into weaker rules.
- Map each implemented rule to exact clause/subclause and record normative/informative status, applicability conditions, exceptions and interpretation approval.
- Keep standards content, rule definitions, validation engine version and project compliance results separately versioned.
- Do not claim compliance based on symbol presence, UI display, partial rule coverage or generic engineering heuristics.
- Missing source, unknown applicability, unsupported clause, missing input or unverified calculation must fail closed as **Not Verified / Blocked**, never Pass.
- Keep **Pass, Fail, Warning, Not Applicable, Not Verified/Blocked, and Approved Deviation** distinct.
- A deviation is not compliance. It requires justification, impact assessment, authority, approval and revision provenance.
- Every finding must identify project/model revision, standard edition, clause, rule version, affected engineering identity, actual/expected values, calculation inputs and evidence.
- No compliance certificate or overall-compliant project state while mandatory applicable requirements remain failed, blocked or unverified.

Candidate families to assess include IEC 61131, ISA-5.1, IEC 62424, IEC/ISO/BIS-adopted requirements, applicable CEA regulations and project/client specifications. This is not yet an approved standards baseline; editions, clauses, Indian adoption and legal applicability require authoritative verification.

## 6. Mandatory verification gates

1. **Source and ownership audit:** inspect all callers and preserve Core/Application/UI ownership.
2. **Command-path tests:** add/remove/move/toggle rung and all component/connection edits use Application commands and preserve undo/redo.
3. **Execution tests:** active-project gating, simulation clock, measurement input resolution, interlock behavior, action dispatch, blocked/failed/invalid outcomes and atomicity boundaries.
4. **Diagram-language tests:** parser/type checker/graph validation and deterministic execution for each supported language.
5. **Persistence tests:** save/reopen, migration, identity preservation, revision and activation rollback.
6. **Qt runtime acceptance:** visible toolbar, palette, canvas, inspector, status/diagnostics, resizing, selection, navigation and keyboard interaction.
7. **Standards verification:** clause-to-rule traceability, independent reference cases, boundary/negative tests and approved deviation behavior.
8. **Cross-view acceptance:** navigate between SLD equipment, measurement channels, Control consumers and Protection references without duplicated identities.
9. **CI and regression:** run targeted tests first, then relevant broader suites; record exact commit SHA and run URLs.
10. **Contribution review:** re-fetch PR #1696 head, inspect the exact Control-only diff, preserve fork-only work and contribute the reviewed changes into the existing #1696 head branch.

## 7. Release/acceptance policy

Source presence is not acceptance. An authored test is not a passed test. Static inspection is not runtime verification. A partial implementation is not a complete workbench. No standards-compliance claim is permitted without complete applicable clause coverage and reproducible evidence.

**Current status:** Control implementation started. Initial Ladder toolbar/execution vertical slice is source-implemented; runtime verification pending. Full Control workbench remains open.


## 2026-12-14 — delivery target corrected to PR #1696

- Product-scope decision: the Engineering Workbench is one integrated workbench. SLD, Control, Protection and Studies, plus shared navigation, tool shelves/toolbars, Explorer, Inspector, diagnostics/status, project/revision lifecycle, persistence, command routing and cross-view integration belong in PR #1696.
- The earlier PR #1696 body statement treating Control/Protection as separate follow-on contributions is superseded. Control implementation on this branch is an implementation slice to be contributed into the PR #1696 head branch, not a separate product-delivery PR.
- The Control feature branch remains a working branch in the Madhuri fork. Before contribution, reconcile its fork-specific history against the current PR #1696 head without dropping fork-only work; isolate and verify the Control diff; then contribute to the PR head branch through a reviewable cross-repository contribution. Do not directly edit Subhendu main or force-push/reset either branch.
- Existing source changes and tests remain unexecuted; CI and GUI acceptance are still pending. Integration into PR #1696 does not imply acceptance.


## 2026-12-14 — cross-view selection lifecycle correction

- Control shares the canonical UI SelectionManager with other discipline workspaces. Previously, a selection event containing only an SLD/Protection/Study identity returned without clearing the Control-local selection, leaving a stale component/rung/connection target visible in the Control Inspector.
- Updated the Control selection projection to clear its local component, rung and connection selection when the shared selection does not identify a current Control component. Canonical shared selection remains owned by SelectionManager; this does not mutate Core/Application state.
- Added a Qt regression for external-workbench selection invalidating the stale Control Inspector target. Test authored; execution/CI/GUI verification pending.


## 2026-12-14 — Ladder rung ordering completion increment

- Added a symmetric Move Down action alongside Move Up in the Control toolbar.
- The workspace resolves the selected rung from the Application read model, rejects stale selection and the last-rung boundary, and dispatches immutable `MoveLadderRung` with the next order through `Application.execute()`.
- Extended the toolbar command-dispatch regression to verify the Move Down command identity, selected rung identity and target order.
- Regression is authored; test execution and CI remain pending. This is not full Ladder authoring or GUI acceptance.


## 2026-12-14 — Control signal connection removal increment

- Exposed the selected connection's canonical source-component/output and target-component/input identity through a read-only LadderInteraction property.
- Added a Remove Connection toolbar action. The workspace confirms the exact identity still exists in the current Application read model and then dispatches immutable `DisconnectControlSignals` through `Application.execute()`. Stale selections are cleared and rejected.
- Extended the toolbar command-dispatch regression to assert the exact disconnect command payload.
- Regression is authored; test execution, CI and live canvas selection/removal acceptance remain pending.

- Added a negative regression proving that a stale selected connection is cleared and rejected without dispatching an Application command.


## 2026-12-14 — Direct Control connection selection

- Fixed the normal canvas click-selection path: component hits remain primary; connection hits now resolve the canonical four-part source/output/target/input identity before rung/background handling.
- Selecting a connection clears stale component/rung Inspector targets and publishes the connection identity through the shared SelectionManager's typed `CONNECTION` domain.
- Selecting a component, rung or blank canvas clears any prior Control connection selection. Blank-click cleanup also removes the typed connection identity from the shared selection authority.
- Added regression coverage for direct connection hit selection, canonical typed selection, stale Inspector clearing and blank-click deselection.
- Tests are authored only; execution, CI and live Qt hit-target verification remain pending.


## 2026-12-14 — Visible connection selection projection

- Exposed each projected Control connection's canonical four-part identity as its graphics `object_id`, allowing shared selection lookup to resolve the connection graphics wrapper.
- Updated the Control workspace connection-selection projection to clear prior graphical selection and visibly select the matching connection line; clearing the connection selection removes the highlight.
- Added a regression for selected-line highlight and highlight clearing.
- Tests are authored only; execution, CI and live Qt GUI acceptance remain pending.


## 2026-12-14 — Ladder component move lifecycle hardening

- Audited the existing two-point Move Component interaction and retained the existing immutable `MoveLadderElement` → `Application.execute()` path. No second drag-mutation or command authority was introduced.
- Corrected same-rung movement to calculate the insertion list after removing the source component. The previous implementation reused a stale pre-move rung snapshot, which could reinsert the same component identity and violate the rung's unique-component invariant.
- Added explicit source-placement and destination-rung preflight in the Application service. Unknown/unplaced component IDs and stale destination rung IDs now reject before mutation.
- Preserved component IDs and LogicEngine connection endpoint identities during cross-rung movement. Added transaction rollback coverage to restore the original rung/position without changing the signal connection identity.
- Added regression cases for same-rung reorder, cross-rung move with a live signal connection, rollback, and stale/unknown identity rejection.
- Source and test changes are committed and fetched back. Tests have not been executed; CI and interactive Control GUI acceptance remain pending. The broader Control move interaction, snapping policy, Inspector continuity and visible route reprojection are not marked accepted.


### Control move selection/Inspector refresh follow-up — 2026-12-14

- The Application event coordinator rebuilds the Control canvas from the new read model after a successful move. The previous workspace refresh reconciled IDs but did not reapply the selected component's graphics highlight or refresh its component Inspector projection.
- The presentation refresh now reprojects a still-valid selected component and its Inspector from the new read model, or restores a still-valid selected connection/rung. Stale connection identities are cleared from the shared typed SelectionManager domain.
- Added an Application-event regression that moves a selected component within a rung and asserts the projected graphics item remains selected and the Inspector receives the updated position.
- Regression authored; test execution, CI and interactive GUI acceptance remain pending.


### Control component move destination-preview interaction — 2026-12-14

- Corrected the Move Component interaction from a component-to-component second click into a source-to-destination workflow. After selecting a source component, the second click now targets any snapped position on a valid Ladder rung; an existing component is not required at the destination.
- Added a transient semantic preview using the source component's actual component type. The preview follows the destination rung/position and is cleared with an explicit invalid-target status when the cursor is outside all rung snap tolerances.
- A stale/deleted source component clears the pending move and preview. Invalid destination clicks do not consume the pending source selection, allowing correction without restarting the workflow.
- A successful Application command clears the move interaction; a rejected command keeps the source armed for a corrected destination. Persistent mutation remains exclusively `MoveLadderElement` through `Application.execute()`.
- Added a Qt regression for preview type/position, empty-slot destination commit and invalid-target retry behavior. Test authored but not executed; CI and live GUI acceptance remain pending.


### Control move insertion-boundary validation — 2026-12-14

- Destination preview and commit preflight now enforce the Ladder model's insertion-index contract. Valid indices are contiguous insertion positions from zero through the destination rung's current element count; for a same-rung move, the source is first excluded from that count.
- Out-of-range snapped positions are reported as invalid before dispatch and the pending source remains selected for correction. This avoids showing a seemingly valid empty gap that the Application model would reject.
- The Qt regression now covers a valid cross-rung move into an empty rung, invalid insertion position feedback/retry, and invalid rung feedback/retry. Test authored but not executed.


## 2026-12-14 — Control project-history and persistence integration

- Control commands remain in the canonical Application project-scoped CommandManager history. Control toolbar Undo/Redo now use the existing undo_project() / redo_project() facade and can_undo_project() / can_redo_project() availability; no second history manager exists.
- The Control update coordinator observes ApplicationEvent once: every Application event refreshes project-history affordances, while Control/project lifecycle/measurement/wiring events refresh the Control projection.
- Selected component deletion now clears the stale component identity from the canonical SelectionManager. Selected Control signal connections have a read-only Inspector projection.
- The Control command boundary validates project engineering signal mappings after component removal, component reconfiguration and action-binding removal. If a destination or action identity would be stranded, the existing transaction journal rolls back the mutation.
- Added authored Application regressions for rung and component inverses, rung ordering/enabled state, component configuration and same/cross-rung movement, signal connection create/remove identity, explicit dependency create/remove, action binding/interlock/dynamic-association create/remove, signal mapping undo/redo, rejected commands, rollback and complete project save/reopen.
- Added authored Qt regressions for project-history toolbar routing, history availability, Inspector refresh and canonical selection preservation/cleanup.
- Tests have not been executed. CI and interactive Qt GUI acceptance remain pending; no passing test result is claimed.

## Delivery routing clarification — 2026-12-14

- Working branch: madhuri196mishra-cpu/GridForge:integration/control-workbench-1696-current.
- Destination: existing Subhendu PR #1696 head branch only. Earlier PR #1700 mentions are historical branch bookkeeping, not a change in the requested destination.
- No new independent delivery PR is created by this work; no PR is retargeted to #1700 or main.


## 2026-12-14 — Final live reconciliation checkpoint

- Latest existing Subhendu PR #1696 head included: `e47ffcb912ed618d83d7c6e6f93a4946f163c3b8`.
- Madhuri branch head at this checkpoint: `dbf717d37089e60b94126a5f0f16c1f3c970158a`; compare against the PR #1696 head: 79 commits ahead, 0 behind.
- Repeated non-force reconciliations preserved upstream-only `core/application/draft/network.py` changes and Modification Register entries while retaining the Control implementation and additional Qt regressions authored during the concurrent branch work.
- Fetched back all 15 changed Control/audit/register paths. Current fetched Qt regression file is 535 lines; the Application history/persistence regression file is 296 lines.
- GitHub Actions returned no workflow runs for the final reconciliation commit. Tests remain authored but not executed; no CI pass or live GUI acceptance is claimed.
- This is the Madhuri contribution branch aligned to the existing #1696 head, ready for incorporation into that existing PR. The upstream PR head itself was not modified from this branch. No new independent PR was created, no retarget to #1700 occurred, and main was not modified.
