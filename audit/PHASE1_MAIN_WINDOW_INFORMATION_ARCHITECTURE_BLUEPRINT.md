# Phase 1 — Main-Window Information Architecture Blueprint

**Date:** 2026-12-28  
**Baseline:** PR #2022 head `9bea7d2dac830bcad6e752c555c007f2cc436c20`; implementation branch `workbench/study-mode-enforcement-final-2026-12-28`  
**Status:** Source-informed blueprint for the next implementation tranche; not visual acceptance.

## 1. Design objective

One professional engineering workbench with a large task surface, stable navigation, compact command access and context-sensitive engineering properties. The shell must reduce duplicated controls without hiding essential engineering workflows. It must not make all four disciplines look or behave like the same editor.

## 2. Global hierarchy

1. **Native menu bar:** application/project, edit/history, view/panels, engineering/study tools and help categories only after a complete action inventory assigns each action one primary menu home. Retain the existing single Modes menu; do not create a competing Workspaces menu.
2. **Row 1 — project and navigation:** compact project lifecycle commands, workspace/focused-surface navigation and a concise project/revision/save indicator. Keep high-frequency global actions here; do not turn it into a second menu.
3. **Row 2 — contextual engineering actions:** curated actions for the active discipline, operating mode and selection. It is not a full tool catalogue.
4. **Left engineering area:** Project Explorer and the active discipline's Tool Shelf/catalogue. Keep hierarchy navigation and equipment/tool discovery distinct.
5. **Central task surface:** largest available region. SLD drawing, Control Ladder/FBD, Protection engineering view or Studies analysis/results view.
6. **Right Inspector:** context-sensitive properties/settings/read-only details for the selected object, function or result. It must not be a second Explorer or a duplicate tool catalogue.
7. **Bottom information area:** Elements and Messages/Diagnostics for SLD and other relevant workflows; Study Cases/results remain in their existing study-owned surface.
8. **Right utility rail:** compact panel visibility and display utilities only. It may project canonical actions, but cannot own new behavior or duplicate full tool discovery.

## 3. Discipline composition

| Discipline | Left area | Central surface | Right area | Bottom / supporting |
|---|---|---|---|---|
| SLD | Project Explorer + full Equipment Tool Shelf | Large uninterrupted SLD canvas | Selected equipment Properties/Inspector | Elements + Messages; document tabs and status remain compact |
| Control | Control project/logic explorer + Control Tool Shelf | Ladder or FBD editor | Component/port/configuration Inspector | Diagnostics, execution feedback and rung/block navigation where already owned |
| Protection | Protection function/configuration catalogue and project context | Protection logic/settings/coordination workspace | Relay/function settings, measurement provenance and binding Inspector | TCC/coordination/evidence panels and Messages as appropriate |
| Studies | Study Cases and study/result navigation | Study authoring or result-specific chart/table/report surface | Study configuration, parameters, provenance and result Inspector | Result catalogue/archive/diagnostics; no forced SLD graphics viewport |

Discipline-specific subviews remain owned by their respective workspace. Shared shell geometry and navigation conventions do not justify duplicating domain data or forcing a shared editor widget.

## 4. Mode × discipline behavior

| Active discipline | Edit Mode | Study Mode |
|---|---|---|
| SLD | Base network authoring tools and properties enabled | Equipment selection/inspection, read-only properties and viewport navigation only |
| Control | Ladder/FBD base logic authoring and configuration enabled; live runtime where supported | Logic inspection/navigation only; no base logic edits or live Control runtime |
| Protection | Relay/function settings, measurement bindings and base configuration authoring enabled; live operations where supported | Read-only settings/provenance inspection; no base changes or live Protection operations |
| Studies | Study execution/authoring controls unavailable; existing results may be read/exported where supported | Study Case authoring/configuration, supported execution, result inspection/comparison/archive/report enabled |

Application owns the global Edit/Study state. Active discipline is independent. The Modes menu projects the state and provides discipline navigation. Both toolbar rows refresh from the same authoritative state. Study Mode tool shelves may be visible for reference only when every mutating tool is disabled and cannot be activated.

## 5. Pane behavior and space allocation

- The central task surface receives all space not required by visible supporting regions.
- Left, right and bottom regions must be independently collapsible; the active task must not lose its identity or selection when a supporting region is hidden.
- SLD defaults should show Explorer, Tool Shelf and Inspector, with Elements and Messages independently available/collapsible. This is a hierarchy decision, not a fixed pixel prescription.
- Control/Protection defaults should expose only the explorer/tool and Inspector regions relevant to the active subview.
- Studies should prioritize study-case/result navigation and chart/table readability over diagram-oriented panel defaults.
- User splitter sizes and visibility preferences take precedence after initial defaults; reset-to-default must be a deliberate action.
- Do not add a second dock manager or a parallel pane-state store. Use the existing Area → Editor → Region and preference ownership.
- Do not invent permanent panel widths from reference screenshots. Derive minimums from content and validate at target window sizes when GUI acceptance is authorized.

## 6. Action placement rules

- Every function has one canonical action definition/handler and one Application/domain authority.
- Menus are the primary categorized command home; Row 1/Row 2 are high-frequency projections; shortcuts and command palette are alternate access paths.
- Full catalogue discovery belongs in the discipline Tool Shelf.
- Utility rail owns only compact view/panel utilities.
- Selection-specific context menus expose only actions whose applicability depends on selected object/capability.
- No generic shared canvas navigation context menu.
- Zoom/Pan/Fit/Reset use the existing NavigationController or discipline equivalent. Choose one primary visual access point per active workspace after the exhaustive overlap audit.
- No placeholder, decorative or nonfunctional controls.

## 7. Detailed acceptance criteria

### Shell and navigation
- [ ] Exactly one native Modes menu; no duplicate native Workspaces menu.
- [ ] Edit Mode changes only Application mode; it does not activate SLD or change discipline.
- [ ] Study Mode parent changes only operating mode; submenu changes discipline and mode with rollback on failed activation.
- [ ] `studies` alias always normalizes to canonical `study`.
- [ ] Project/Libraries/Reports aliases route to canonical workspaces and preserve project identity.
- [ ] Project/revision/save state is read-only projection of Application/lifecycle state.

### Toolbars and action authority
- [ ] Row 1 contains only project/application and navigation actions; Row 2 only curated discipline/mode actions.
- [ ] Both rows refresh enabled/visible/checked state on mode, discipline, selection, project and history changes.
- [ ] No full SLD equipment catalogue in Row 2.
- [ ] Utility rail and Row 2 reuse canonical action IDs; any repeated action has a documented distinct reachability purpose.
- [ ] Every menu, toolbar, shortcut, palette and context-menu route dispatches the same canonical action and respects Application authorization.
- [ ] No duplicate command handlers or parallel action/tool registries.

### Panes and discipline surfaces
- [ ] SLD has a dominant canvas and independently collapsible Explorer, Tool Shelf, Inspector, Elements and Messages.
- [ ] Control Ladder and FBD retain their own editing semantics and contextual Inspector.
- [ ] Protection retains specialist relay/function/measurement/TCC/coordination workflows.
- [ ] Studies uses chart/table/report surfaces suited to analysis; it is not forced into the diagram canvas.
- [ ] Hiding a pane does not destroy selection, project identity, active tool or persistent work.
- [ ] Splitter/visibility preferences restore and reset through existing preference ownership.

### Read-only Study Mode
- [ ] SLD/Control/Protection remain navigable and inspectable.
- [ ] Base model editors, tool activators, keyboard shortcuts and direct Application APIs reject base mutations.
- [ ] Study Case changes/results are stored separately and tied to source project/revision.
- [ ] No Study workflow advances the source engineering revision or changes source topology/equipment/logic/settings.
- [ ] Inspector refresh callbacks cannot re-enable base editing controls while in Study Mode.

### Visual and interaction acceptance
- [ ] Capture actual GridForge screens for each discipline and mode at agreed window sizes.
- [ ] Compare against the mapped reference ordinals for hierarchy, density, region proportions, typography, icon clarity, clipping and canvas/chart allocation.
- [ ] Exercise keyboard focus, shortcuts, accessible names, Escape cancellation, selection handoff, pane collapse/restore and project SAVE/DISCARD/CANCEL.
- [ ] Report source, automated test, runtime and GUI evidence separately; no source-only completion is called visual acceptance.

## 8. Implementation order

1. Finish exhaustive action/menu/shortcut/ToolDefinition/context-menu inventory.
2. Close direct Application/plugin/shortcut mutation bypasses and prove Study result/source revision isolation.
3. Complete the pane preference and mode-aware action projection contracts without adding new owners.
4. Refine SLD first-screen hierarchy and actual symbol/icon artwork against mapped references.
5. Apply equivalent shell conventions to Control and Protection while preserving specialist panels.
6. Refine Studies result/analysis navigation and four-discipline reporting.
7. Obtain separately authorized tests and GUI acceptance.

## 9. Current source disposition

The current branch already has the Area → Editor → Region shell, one Modes menu, two toolbar rows, right utility rail, six canonical panels, discipline ToolDefinitions, Application-owned operating mode, and initial mode-aware action filtering. The blueprint does not claim these surfaces satisfy all visual/interaction criteria. Source-only gaps remain in exhaustive action enumeration, exhaustive direct mutation path audit, Study source-revision isolation, report coverage and actual GUI comparison. Pane visibility/splitter preference persistence is already implemented through the single UI-owned WorkspacePreferenceStore + WorkspaceController + WorkspaceRealizer path and editor capture/apply/reset contracts in all four disciplines; do not create another preference owner. The remaining pane work is source-edge-case audit and authorized round-trip/visual acceptance, not a new store.


## 10. Menu taxonomy correction — 2026-12-28

The source menu audit has now fixed the native menu structure. One shared QMenuBar contains File, Edit, Modes, View, Network, Studies and Help. Modes is owned by MainWindow and remains the only discipline/mode selector. MenuPlugin reuses the existing bar and removes only its own menus during teardown.

There is no separate Workspaces menu and no full-catalogue Tools menu. The four discipline destinations live under Modes → Study Mode. Full tool discovery remains in each discipline Tool Shelf; Command Palette is the cross-workbench search surface. Topology/Map are under View → Network Views, and Reports is under Studies. This menu taxonomy supersedes any generic proposal to add a Workspaces or Tools menu.


## 11. Pane preference ownership audit — 2026-12-28

The Phase 1 source audit confirms that pane visibility and splitter preferences already have one canonical implementation. Do not build another persistence layer or parallel pane-state manager.

- `ui/workspace/workspace_preference_store.py`: UI-owned QSettings persistence, schema version 1, canonical workspace-scoped records for SLD, Control, Protection and Study. It validates workspace identity, supported region/splitter IDs, bounded dimensions, proportions and structural-region visibility; invalid/stale/cross-workspace values are ignored safely.
- `ui/workspace/workspace_controller.py`: persists the active workspace before switching, loads the target workspace's preferences, resets incompatible records safely, captures editor presentation on visibility/splitter signals, saves and syncs, and exposes an explicit reset path.
- `ui/workspace/workspace_realizer.py`: applies stored preferences after activating the canonical Area → Editor → Region host and captures current editor presentation for rollback.
- `SLDEditor`, `ControlEditor`, `ProtectionEditor` and `StudyEditor`: each expose region visibility capture, splitter-size capture, preference application and reset contracts; splitter movement emits the shared preference-change signal.
- `ViewportPreferenceStore` remains separate and scoped to logical canvas viewport identity; it is not a competing pane store.

**Disposition:** pane persistence is SOURCE-IMPLEMENTED across all four disciplines. Remaining work is audit of visibility toggles/reset actions and edge cases (hidden/zero-sized children, window resize, workspace activation rollback, corrupt settings and schema evolution), followed by separately authorized round-trip and GUI acceptance. No duplicate preference store is authorized.


## 12. SLD visualisation audit integration — 2026-12-28

Canonical #2022 added a focused source audit of SLD projection, drawing and wire interaction. Its first critical finding (VIS-WIRE-01) is now corrected on this branch: a failed committed-route replacement retires the previous realization before recording the current failure diagnostic, so obsolete geometry is not left visible as current.

The next SLD priorities remain:
1. Prove one renderer-neutral preview/commit transform contract for equipment and Bus terminals.
2. Make wire and bend acquisition tolerances viewport-stable.
3. Validate symbol primitive paint extents against declared catalogue bounds.
4. Replace silent high-priority annotation suppression with deterministic alternate placement/overflow feedback.

These are not all confirmed defects. Preview/commit parity and catalogue bounds are explicit acceptance gaps pending complete source tracing and authorized validation.


## 13. Route persistence and reconstruction audit integration — 2026-12-28

Canonical #2022 extended the SLD source audit through electrical insertion/reconnection and save/reopen route reconstruction. The source audit confirms that Core connectivity and SLD route presentation are serialized independently; endpoint descriptors and authored route ownership/bends are retained in the SLD document; the renderer re-resolves endpoint anchors and regenerates automatic routes from current scene obstacles.

VIS-WIRE-01 is now source-corrected on this branch. Remaining high-value SLD work is not another pane or menu layer: it is exact preview/committed geometry parity for equipment, Bus, CT and PT/CVT insertion; source/target reconnection through save/reopen; viewport-stable hit tolerances; symbol primitive bounds; and deterministic annotation overflow. Treat these as explicit source/acceptance gaps, not presumed defects.
