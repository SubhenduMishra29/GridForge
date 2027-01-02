# Phase 0 — Function Ownership and Action-Surface Inventory

**Review date:** 2026-12-28  
**Repository:** `madhuri196mishra-cpu/GridForge`  
**Implementation branch:** `workbench/study-mode-enforcement-final-2026-12-28`  
**Canonical baseline:** SubhenduMishra29/GridForge PR #2022, head `5bf9e25ee1c5010b14a63a01ac8690a5a09c5abe`  
**Evidence class:** GitHub source inspection and fetch-back only. This is not runtime, test, or GUI acceptance.

## 1. Purpose and rules

This inventory completes the Phase 0 source-level mapping from user entry point to canonical action, UI controller/tool, Application boundary, engineering owner and read projection. It also distinguishes legitimate repeated access points from duplicate command ownership.

Rules:
- An action ID and its handler belong to the canonical action/router/controller path. A menu, toolbar, utility rail, shortcut or command-palette result may expose that action; it does not own a second implementation.
- Core owns engineering truth. Application owns authorization, lifecycle, revisions, transactions, commands/services, persistence orchestration and read models. UI owns presentation and interaction.
- A source-present feature is not automatically complete, standards-validated, visually accepted or safe for production use.
- Where the inspected source did not establish a single named owner or complete end-to-end route, the entry is marked **owner/path requires deeper audit**, not guessed.

## 2. Native menus and navigation

| Surface | Source evidence | Actual responsibility | Ownership / disposition |
|---|---|---|---|
| Native Modes menu | `ui/main_window.py::configure_engineering_chrome` | Edit Mode state action plus Study Mode submenu for SLD, Control, Protection and Studies | One mode/navigation menu. Edit is state-only; Study submenu selects discipline. Application owns operating mode; MainWindow projects it. |
| Study Mode destinations | `ui/main_window.py::_select_study_workspace`, `_sync_study_mode_menu`; `ui/workspace/workspace_defaults.py` | Select one active discipline; normalize visible `studies` alias to canonical `study` workspace | WorkspaceController/host owns activation; no second workspace owner. |
| Focused navigation aliases | `MainWindow.configure_engineering_chrome`, `main.py` workspace composition | Project, Libraries, Reports and other focused surfaces route into canonical workspaces | Navigation aliases, not separate engineering domains. Keep only where their focus target is distinct and clear. |
| Native menu categories | `ui/plugins/menu_plugin.py::default_menus` plus MainWindow Modes menu | File, Edit, Modes, View, Network, Studies and Help share one QMenuBar; Modes is MainWindow-owned, categorized menus are MenuPlugin-owned | Duplicate Workspaces and full-catalogue Tools menus removed; Topology/Map are under View → Network Views and Reports under Studies. |

## 3. Toolbar and command surfaces

| Surface | Source evidence | Actual responsibility | Ownership / disposition |
|---|---|---|---|
| Row 1 — project/application commands | `MainWindow.configure_project_command_toolbar` | Frequent project commands such as Save and project Undo/Redo; state refreshed from UIActionRouter | Presentation projection only. Undo/Redo hidden in Study Mode. Project lifecycle/Application remains authoritative. |
| Workspace navigation toolbar | `MainWindow.configure_engineering_chrome` | Switch focused workspace/navigation alias; Alt+1… shortcuts; show project/revision/save status | WorkspaceController/WorkspaceSurfaceHost owns activation and project state; toolbar is a projection. |
| Row 2 — contextual engineering toolbar | `MainWindow.configure_contextual_toolbar` | Curated high-frequency actions for active discipline and mode | Uses canonical action IDs and UIActionRouter. Full equipment/tool catalogue must remain in Tool Shelf, not duplicated here. |
| Right utility rail | `MainWindow.configure_utility_rail` | Compact panel/display and viewport utilities | Reuses the same action IDs/router as contextual toolbar. Repeated access to the same action is intentional; no duplicate handler. Audit overlap by workspace before deleting controls. |
| Discipline Tool Shelves | `main.py` ToolDefinition composition; `ControlSurfaceHost`; discipline workspace tool definitions | Full discovery/activation catalogue for the active discipline | ToolDefinition/Tool runtime and existing controller/activator own tool semantics. Not a second toolbar catalogue. |
| Command Palette | `ui/core/action_catalog.py` action `help.command_palette`, shortcut Ctrl+K | Search and dispatch canonical actions | Action router remains the only dispatch authority. Search/palette implementation acceptance remains separately tracked. |
| Keyboard shortcuts | `ActionDefinition.shortcut` in `ui/core/action_catalog.py`; workspace Alt+N in MainWindow | Alternate access to canonical actions and navigation | Must dispatch the same canonical action and obey the same enabled-state policy. No separate command semantics permitted. |
| Selection-specific context menus | SLD selection-aware context menu and discipline-specific context actions | Commands whose availability depends on selected object/capability | Retain where genuinely contextual. Generic shared canvas navigation menu is removed. Inventory every specialist context menu before declaring this category complete. |

### Canonical action examples observed

- Project: `project.new`, `project.open`, `project.save`, `project.save_as`, `project.close`, `project.merge_preview`.
- Workspace/view: `view.sld_workspace`, `view.control_workspace`, `view.protection_workspace`, `view.study_workspace`, `view.libraries_workspace`, `view.reports`, `view.maximize_editor`.
- View/panels: `view.toggle_explorer`, `view.toggle_tool_shelf`, `view.toggle_elements`, `view.toggle_inspector`, `view.toggle_messages`, `view.toggle_tool_settings`.
- Shared navigation: `pan`, `zoom_in`, `zoom_out`, `fit_view`.
- SLD authoring/history: `sld_select`, `sld_move`, `sld_wire`, `copy`, `paste`, `delete`, `undo`, `redo`, `edit.rotate`, `edit.rotate_ccw`.
- Help: `help.command_palette`, `help.getting_started`, `help.about`, `help.recovery_artifacts`.

This list is a source-grounded sample from `ui/core/action_catalog.py`, not a complete export of every dynamically registered ToolDefinition or every menu item.

## 4. Panel and region ownership

| Panel/region | Source evidence | Responsibility | Ownership / duplication rule |
|---|---|---|---|
| Project Explorer | `ProjectPanelWidget`, `PROJECT_PANEL` in `ui/panels/default_panels.py` | Project/document/equipment hierarchy and navigation | One hierarchy projection; not the equipment catalogue search engine. |
| Equipment Browser / Tool Shelf | `EquipmentPanelWidget`; discipline ToolShelf and ToolDefinitions | Equipment catalogue discovery vs active-tool discovery | Different responsibilities; do not merge into one generic registry. SLD full equipment catalogue is not a Row 2 toolbar. |
| Properties / Inspector | `PropertiesPanelWidget`, logical PropertiesPanel, discipline inspectors | Context-sensitive property inspection and validated editing | One selected-object context per discipline; Application commands own mutation. Study Mode disables base-data editors. |
| Elements | `ElementListPanelWidget` | SLD element list and selection projection | Reuse existing projection; do not add a second element catalogue. |
| Messages / Events | `MessagesPanelWidget` | Searchable/filterable diagnostics and action feedback | Shared messages projection; do not duplicate in editor and shell. |
| Study Cases | `StudyCasesPanelWidget` | Study-case authoring, selection, run/cancel and result workflow | Study artifact workflow; author/run controls are Study Mode only. |
| Tool Settings / Overlay | Existing Editor Region composition | Contextual parameters and temporary editor overlays | Region visibility/persistence owner; not independent docks or pane manager. |
| Status | MainWindow status/project state and status plugin | Compact project/save/revision and transient status | Presentation projection; no separate project identity state. |

The six canonical default panel IDs are `project`, `equipment`, `properties`, `element_list`, `messages`, and `study_cases`. Legacy QDockWidget wrappers are not intended as a second pane surface; the composition detaches widgets into Area → Editor → Region.

## 5. Four-discipline function ownership matrix

| Engineer journey / function | UI entry and interaction owner | Application boundary | Engineering truth / read projection | Phase 0 classification |
|---|---|---|---|---|
| SLD equipment placement and draft geometry | SLD ToolShelf/ToolManager, GraphicsView and SLD interaction/controller | DraftNetwork lifecycle; canonical command execution and guarded draft commit | Core Network/equipment/terminal identities; SLD document/layout/render projection | **Required**; source-present, full end-to-end acceptance open |
| SLD connectivity, terminal and wire authoring | SLD wire/terminal tools and controller | Immutable connectivity commands through Application.execute; phase-domain command entrypoint has explicit Edit guard | Core topology, terminals and connections; network/element read models | **Required**; source-present, standards/visual acceptance open |
| SLD properties, validation and history | PropertiesPanelWidget and canonical action router | Application commands, validation and revision/history services | Core equipment state; Properties/Validation projections | **Required**; broad source implementation, detailed GUI acceptance open |
| SLD document lifecycle and reports | Document tabs/workspace host; Reports navigation | ProjectWorkspaceAdapter/Application lifecycle; `build_sld_report`, report package/catalog | SLD document/project identity; immutable EngineeringReportDocument/read catalog | **Required**; report source exists, template/export/acceptance gaps require audit |
| Control Ladder/FBD authoring | ControlWorkspace, discipline ToolDefinitions, Ladder/FBD interactions | Application command boundary and Control service; execution lifecycle APIs | Control configuration/logic and typed ports/connections; Control read model | **Required**; source present, typed interaction/persistence journey acceptance open |
| Control runtime and feedback | Control toolbar/workspace runtime controls | Application `execute_control_cycle`, scheduler/cycle/feedback APIs; Edit-only policy | Control engine/runtime state and feedback read projections | **Required where supported**; Study Mode blocks live runtime; runtime acceptance not claimed |
| Control configuration and reporting | Control Inspector and report workflow | Application command/service and `build_control_cycle_report` | Control configuration/read model and EngineeringReportDocument | **Required**; source path exists, full report completeness/export acceptance open |
| Protection relay/function settings | ProtectionWorkspace and ProtectionInspector | Application update/configuration APIs and canonical commands | Protection configuration, relay/function settings and Protection read model | **Required**; source present, comprehensive function coverage/commissioning acceptance open |
| CT/PT/CVT measurement provenance and binding | Protection measurement/binding Inspector and instrumentation surfaces | Application measurement/binding/wiring command services | Core measurement channels, instrumentation and provenance records; Protection read models | **Required**; provenance/commissioning evidence remains a key gap |
| Protection TCC/coordination and zones | Protection TCC/Coordination/Zone panels | Application Protection configuration/study commands | Protection settings, zones and study/evidence projections | **Required**; Zone authoring is partial; coverage, trip-path and coordination acceptance open |
| Protection live operation and study evidence | Protection runtime/Inspector and Study workflows | Application live Protection evaluation (Edit-only) vs snapshot/differential study evaluation (Study-only) | Protection execution records, audit and study result projections | **Required**; preserve strict separation of live operations and study evaluation |
| Protection reporting | Protection report workflow | Application `build_protection_cycle_report` and report package/catalog | Protection read models and immutable report document | **Required**; source entry exists; content coverage/export acceptance open |
| Study Case create/re-author | StudyCasesPanelWidget and StudyEditor/StudyToolRuntime | Application `create_study_case`, `update_study_case`, submit APIs | StudyService definitions and project/activation-scoped StudyCase records | **Required**; Study Mode only |
| Supported study execution and result freshness | StudyEditor, StudyCasesPanelWidget and study runtime | Application `execute_study_case`, `execute_study`, StudyService and solver boundary | Study results with source project/revision/provenance; archive/read services | **Required**; only validated solver contracts may be exposed |
| Study compare/archive/report | Study result views, archive and Reports navigation | Application study read/archive APIs; `build_study_report`, report package/catalog | Study result/read models and EngineeringReportDocument | **Required**; source paths exist, comparison/archive/report acceptance remains open |
| Cross-workbench project identity/lifecycle | Workspace navigation, project commands, document tabs | Application ProjectLifecycle/ProjectWorkspaceAdapter and SAVE/DISCARD/CANCEL transition boundary | Project context, revision service and lifecycle read projections | **Required**; one shared identity across disciplines |
| Cross-workbench selection/navigation/diagnostics | WorkspaceSurfaceHost, selection manager, Inspector and Messages | Application read models; routed actions | Discipline-scoped selection and read projections | **Required**; preserve discipline-specific selection authority |
| Preferences and pane persistence | Existing workspace/region visibility and splitter preference paths | Existing Application/persistence integration where defined | Workspace preference/read state | **Important**; exact save/restore/reset acceptance still open |

### Owner boundaries to preserve

- Core never imports Qt and is not mutated directly by UI.
- Application is the authorization/transaction/lifecycle boundary. UIActionRouter is not a security boundary.
- SLD presentation/document layout is not a second owner of electrical topology.
- Control and Protection remain separate domain owners; shared canvas interaction does not imply shared engineering semantics.
- Study artifacts/results are not source-network edits. Study execution must retain source revision/provenance.
- EngineeringReportDocument/catalog is the shared report artifact/read surface; do not create per-discipline competing report registries.

## 6. Cross-surface duplication and alias disposition

| Observed overlap | Classification | Decision |
|---|---|---|
| Utility rail and contextual toolbar can expose the same canonical view action | Intentional repeated access to one action | Keep only if each access point serves a distinct reachability need; never create separate handlers. Review per workspace for clutter. |
| Menus, toolbars, shortcuts and command palette can dispatch the same action ID | Intentional alternate access | Same UIActionRouter/action definition; one handler and one Application authority. |
| Project Explorer and Equipment Browser both expose equipment-related information | Legitimate distinct responsibilities | Hierarchy/navigation vs catalogue discovery; do not merge without user-journey evidence. |
| Tool Shelf and contextual toolbar both contain engineering-related controls | Potential duplicate discovery | Full equipment/tool catalogue belongs in Tool Shelf; Row 2 is curated. SH-11 source correction removed the full SLD equipment list from the contextual toolbar. |
| Project/Libraries/Reports navigation aliases | Focused-surface aliases | Route to canonical workspaces; do not create duplicate workspace/project/report owners. |
| SLD/Control/Protection each have Inspectors or contextual properties | Legitimate discipline-specific projections | Preserve specialist fields and behavior; share conventions, not data semantics. |
| Generic canvas context menu vs viewport toolbar/utility actions | Unnecessary duplicate navigation surface | Generic shared canvas context menu remains removed; explicit navigation methods remain. |
| Legacy dock wrappers vs Area→Editor→Region | Competing presentation surfaces | Do not reattach compatibility docks as a second panel manager. |

## 7. Phase 0 gap classification

**Required, source present but not accepted:** complete SLD authoring/report journey; Control Ladder/FBD authoring, typed ports, persistence and runtime feedback; Protection configuration, CT/PT/CVT provenance, coordination/evidence and report; Study Case lifecycle, supported solver execution, result freshness/comparison/archive and report; shared project lifecycle and revision/provenance.

**Required, source gap or partial:** complete Protection Zone coverage/trip-path/commissioning; dedicated 3D cabinet/panel design; Electrical CAD/wiring workbench; fully proven four-discipline report coverage/export; exhaustive public Application mutation/shortcut/plugin bypass audit; source-revision isolation proof for Study Mode.

**Important:** user-resizable splitter/pane preference round-trip, saved plot layouts, command palette quality/accessibility, cross-discipline trace navigation, reusable Control templates, richer result navigation.

**Optional/deferred:** unsupported specialist studies without validated solver contracts, vendor-specific PLC/relay integrations, specialist 3D/panel design beyond a separately approved scope, external document-management integration, multi-user collaboration/administration.

**Unnecessary:** duplicate action handlers, second dock/pane manager, duplicate tool/action registries, full SLD equipment catalogue in Row 2, generic shared canvas navigation context menu, mirrored diagnostics panels and decorative/nonfunctional controls.

## 8. Phase 0 acceptance checklist

- [x] Archive accounting: 57 entries, 54 unique payloads; duplicate aliases 30, 36 and 52 documented.
- [x] Six-family reference classification includes all 54 unique ordinals; hybrids and electrical CAD/panel references are identified.
- [x] Product/architecture and approved Edit/Study contracts are recorded.
- [x] Operating-mode owner is Application; UI mode/menu state is a projection.
- [x] Canonical menu/navigation, two toolbar rows, utility rail, action catalogue, shortcut, ToolShelf and panel responsibilities are inventoried at source level.
- [x] Four-discipline function ownership and initial required/important/optional/unnecessary/deferred classification are recorded.
- [x] Legitimate aliases and repeated access points are distinguished from duplicate command ownership.
- [x] Enumerate the static MenuPlugin top-level categories and nested menu actions; remove duplicate Workspaces and Tools catalogues.
- [ ] Exhaustively enumerate dynamically registered ToolDefinitions, every shortcut collision/context, command-palette results and every specialist context-menu route.
- [ ] Verify every row in the ownership matrix against complete command/service/Core/read-model call paths, including nested transactions.
- [ ] Complete per-reference screen-by-screen comparison and authorized GUI acceptance.
- [ ] Complete Study Mode direct-mutator/plugin/shortcut audit and source-revision isolation acceptance.

**Phase 0 status: SOURCE-LEVEL REQUIREMENTS AND OWNERSHIP BASELINE COMPLETE FOR THE INSPECTED SURFACES; EXHAUSTIVE ACTION ENUMERATION AND VISUAL/INTERACTION ACCEPTANCE REMAIN OPEN.**


## 9. Native menu ownership correction and duplication removal — 2026-12-28

A deeper inspection of ui/plugins/menu_plugin.py exposed two source defects missed by the earlier bounded menu pass:

1. MenuPlugin.initialize() created a new QMenuBar and installed it on MainWindow after MainWindow.configure_engineering_chrome() had already created the Application-owned Modes menu. This could orphan the Modes menu. MenuPlugin.shutdown() also cleared and deleted the entire menu bar, including menus it did not own.
2. default_menus() defined a separate Workspaces menu repeating SLD, Control, Protection and Study destinations already present in Modes → Study Mode. The Tools menu dynamically listed every routed ToolDefinition, duplicating the full discipline Tool Shelf catalogue.

**Source correction applied:**
- MenuPlugin now reuses MainWindow's existing menu bar and never replaces/deletes the host menu bar.
- It tracks and removes only its own top-level menus during shutdown; MainWindow's Modes menu remains host-owned.
- The single Modes menu is positioned after File/Edit and before View.
- Removed the duplicate Workspaces top-level menu and its four duplicate discipline workspace action definitions/routes, plus the redundant Control/Protection panel aliases.
- Removed the full dynamic Tools menu builder. Tool discovery remains in discipline Tool Shelves; command palette remains the universal search/dispatch surface.
- Moved Topology and Map under View → Network Views; Reports is under Studies. Libraries remains a focused navigation destination.
- The top-level menu composition is now File, Edit, Modes, View, Network, Studies and Help.

**Ownership result:** MainWindow owns the Modes menu; MenuPlugin owns only its categorized menus; both share one QMenuBar. No second workspace selector or full tool catalogue menu is retained. Menus still dispatch canonical action IDs through UIActionRouter.

**Verification:** source edits were fetched back from GitHub. No tests, imports, compilation, CI/workflows, startup, runtime, GUI or screenshot checks were run. Visual menu order, platform behavior and plugin teardown/reinitialize behavior remain unaccepted until authorized GUI/runtime verification.


## Integration reconciliation note — legacy workspace action compatibility (2026-12-28)

The duplicate Workspaces menu and duplicate menu exposure are removed, but the legacy workspace action IDs and MainWindow handler registrations are deliberately retained for compatibility: `ui/plugins/shell_plugin.py` still maps its workspace switcher to `view.sld_workspace`, `view.control_workspace`, `view.protection_workspace` and `view.study_workspace`, and dispatches through UIActionRouter. Do not remove their ActionDefinition/handler registrations until ShellPlugin is migrated or retired and every consumer is reconciled. The Phase 0 menu taxonomy is therefore applied as a presentation change, not a claim that those compatibility routes no longer exist.
