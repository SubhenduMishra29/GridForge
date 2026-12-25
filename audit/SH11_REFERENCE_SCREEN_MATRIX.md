# SH-11 — 57-image reference-to-screen family matrix

**Status:** preliminary visual-family inventory; not a screen-by-screen product comparison.

## Archive identity and handling

- Source: Library file `57-images.zip`.
- Archive entries: 57.
- Unique image payloads: 54 (SHA-256 deduplication).
- Duplicate pairs by archive ordinal: 29/30, 35/36, 51/52.
- Review method: three archive-order contact sheets plus individual full-resolution opens for ambiguous references; all 54 unique payloads were visually reviewed for broad family classification.
- Archive filenames are opaque generated names; ordinal numbers below refer to the 1-based image-file order in the ZIP central directory, excluding the folder entry. Duplicate payload entries retain their own ordinals.
- Contact-sheet review supports broad screen-family classification. Small labels, detailed control states, typography, and exact interaction behavior still require per-screen full-resolution review.

## Corrected reference families and complete archive-ordinal ledger

The following ledger supersedes the earlier preliminary family table and any inconsistent ordinal examples in older notes. It classifies all 57 image entries in ZIP image-file order, including the three exact duplicate pairs. Hybrid references retain separate discipline ownership; an embedded one-line or protection plot does not make the entire screenshot a single-discipline workspace.

| Ordinal | Visual content | Reference family / owner | GridForge comparison surface and boundary |
|---:|---|---|---|
| 1 | PLC ladder program with contact/coil palette, rung canvas and program navigation | Control / Ladder | `ui/control/control_workspace.py`, `ui/canvas/control_canvas.py`, `ui/control/ladder/ladder_projection.py`; direct ladder reference |
| 2 | Electrical wiring/terminal schematic CAD editor | Specialist electrical wiring CAD | No direct GridForge Control/Ladder equivalence established; do not classify as ladder authoring |
| 3 | Protection/transmission evaluation matrix over an SLD with adjacent characteristic plots | Protection + SLD hybrid | Protection evaluation/TCC panels own relay evidence; SLD canvas owns the network drawing |
| 4 | Electrical one-line drawing with project/navigation pane and analytical inset | SLD + analytical-results hybrid | SLD canvas/Explorer plus separately owned study/result surface |
| 5 | Feeder/relay one-line with time-current coordination curves and callouts | Protection + SLD hybrid | Protection TCC/coordination panels; SLD owns the feeder drawing |
| 6 | Dense multi-section network topology with buses, sources and equipment labels | SLD / network modelling | SLD canvas, Project Explorer and Properties Inspector |
| 7 | Transient-stability configuration, signal/event table and phasor plot | Studies / transient stability | Study Case authoring and transient result surfaces |
| 8 | Network one-line with dense toolbar and symbol rails | SLD / network modelling | ToolShelf, SLD canvas and contextual toolbar |
| 9 | Electrical installation design with schedules and cable/protection intersection graph | Specialist electrical installation design | Not a Study report or Protection workspace; no direct GridForge equivalent inferred |
| 10 | ETAP Merge & Sync Wizard with element-by-element Add/Modify/Delete reconciliation | Project data reconciliation / administration | Project import/merge lifecycle surface; not the Study catalogue |
| 11 | Logic Designer canvas with function blocks, signal lines and editing toolbar | Control / function-block logic | Control workspace and logic authoring; current LadderView does not establish full FBD parity |
| 12 | Motor protection evaluation table beside a time-current curve | Protection / motor evaluation | Protection workspace and engineering evaluation/TCC panels |
| 13 | Grid-based network schematic with measurement callouts and top command ribbon | SLD / network modelling | SLD projection, engineering annotations and Inspector |
| 14 | PLC programming environment with variables table, code/function-block editor and component catalogue | Control / PLC programming | Control workspace, Inspector and palette; variables/code-pane parity remains open |
| 15 | Protection Logic editor with function list, logic statements, edit pane and element lookup | Protection / logic authoring | Protection Logic authoring surface; not Control Ladder or SLD |
| 16 | Transformer protection evaluation table and transformer relay coordination plot | Protection / transformer evaluation | Protection evaluation and TCC/coordination panels |
| 17 | Feeder relay coordination curves, device manager and settings table over a one-line | Protection + SLD hybrid | Protection coordination/Inspector owns settings and curves; SLD owns the one-line |
| 18 | Dark electrical one-line editor with symbol/tool rails | SLD / network modelling | SLD canvas, ToolShelf and contextual toolbar |
| 19 | Breaker properties dialog on a one-line, including ANSI protection settings | Protection + SLD hybrid | Protection function/equipment properties with SLD context; not a 3D panel-design screen |
| 20 | Short-circuit diagram with remote voltage/current annotations and a fault-bus marker | Studies / short-circuit analysis | Short-Circuit study authoring/results; underlying network drawing remains SLD-owned |
| 21 | NetPM Projects administration with project identity, path, lifecycle status and archive/activate/deactivate actions | Project administration / lifecycle | Project management surface; do not map project lifecycle actions to Study execution archive controls |
| 22 | CYME transmission network workspace with transient-stability control-block and time-response windows | Studies / transient stability | Study authoring/results and transient result view; network drawing remains SLD-owned |
| 23 | Transient-stability network view with generator power and impedance plots | Studies + SLD hybrid | Study-owned plots and result identity; SLD owns the network projection |
| 24 | 3D electrical cabinet/panel design with embedded electrical drawings and equipment panes | Specialist 3D panel design + embedded SLD content | No direct 3D cabinet workbench evidenced in the inspected GridForge SLD source |
| 25 | EcoStruxure Power Design one-line, breaker properties and time-current coordination curves | Protection + SLD hybrid | Protection configuration/TCC panels and SLD canvas; not a generic project Inspector reference |
| 26 | Annotated electrical network one-line with operating values and highlighted region, without application shell | Electrical network content / SLD semantics | SLD semantic projection only; no UI-shell comparison can be inferred |
| 27 | Multi-panel study analysis: PV curve, transient responses, voltage-stability scatter and network overview | Studies / analytical dashboard | Study result panels and transient/voltage-stability projections; not a Protection coordination view |
| 28 | Dark one-line beside relay settings/device table | Protection + SLD hybrid | Protection settings/Inspector and SLD canvas |
| 29 | ETAP TCC plot beside a network one-line | Protection + SLD hybrid | Protection TCC/coordination and SLD canvas |
| 30 | Exact duplicate of ordinal 29 | Duplicate of Protection + SLD reference | Excluded from unique-reference coverage; retain archive ordinal for traceability |
| 31 | Transient-stability result analysis with signal table and polar plot | Studies / transient result inspection | `ui/panels/transient_result_view.py` and transient result projections |
| 32 | Electrical one-line editor combined with 3D cabinet/panel view | SLD + specialist 3D panel design | SLD drawing is contextual; no direct GridForge 3D cabinet parity inferred |
| 33 | Ladder diagram with project navigation and rung editor | Control / Ladder | ControlWorkspace, ControlCanvas and LadderProjection |
| 34 | Single feeder/equipment diagram with right-side engineering property grid | SLD + Properties Inspector | SLD canvas and `PropertiesPanelWidget`; strong Inspector reference candidate |
| 35 | Trimble protection interface with relay settings and time-current curves | Protection / coordination | Protection Inspector and TCC/coordination panels |
| 36 | Exact duplicate of ordinal 35 | Duplicate of Protection reference | Excluded from unique-reference coverage; retain archive ordinal for traceability |
| 37 | Dark AutoCAD Electrical schematic editor | Specialist electrical wiring CAD | Not direct evidence of GridForge SLD or Control Ladder parity |
| 38 | SEL Grid Configurator Protection Logic editor with expression pane and element lookup | Protection / logic authoring | Protection Logic surface; not SLD or Control Ladder |
| 39 | User Manager with role/permission matrix and account actions | Project administration / access management | User/role administration surface; not SLD or Study execution catalogue |
| 40 | 3D electrical cabinet/panel environment with embedded drawings and device catalogue | Specialist 3D panel design + embedded SLD content | No direct 3D cabinet workbench evidenced by inspected GridForge source |
| 41 | Power-system one-line with protection evaluation/results table | Protection + SLD hybrid | Protection evaluation and SLD network projection |
| 42 | Feeder one-line with relay/protection annotations and coordination assistant | Protection + SLD hybrid | Protection coordination/TCC and SLD canvas |
| 43 | Multi-device time-current coordination plot | Protection / coordination | Protection TCC/coordination panel |
| 44 | PLC function-block diagram with project tree and connected logic blocks | Control / function-block logic | Control workspace and logic authoring; dedicated FBD editor parity remains unproven |
| 45 | Transient-stability time-step results with selectable variables and generator-speed trace | Studies / transient time-series | `ui/panels/transient_result_view.py`; variable-axis/plot configuration parity remains open |
| 46 | Single equipment/feeder diagram with right-side property grid | SLD + Properties Inspector | SLD canvas and PropertiesPanelWidget |
| 47 | EasyPower TCC plot with feeder one-line and relay curves | Protection + SLD hybrid | Protection TCC/coordination and SLD canvas |
| 48 | Feeder one-line, TCC view and sequence-of-operation event report | Protection + SLD hybrid | Protection coordination/evidence; SLD owns the network drawing |
| 49 | PLC function-block programming canvas with block catalogue, signal connections and I/O endpoints | Control / function-block logic | Control workspace and logic authoring; FBD catalogue/editor parity remains open |
| 50 | Electrical control/wiring schematic with contact/coil symbols and symbol/folder panes | Specialist electrical wiring CAD | Not a Protection TCC plot and not direct evidence of GridForge Ladder parity |
| 51 | Main-bus short-circuit device-duty diagram with protection-device annotations | Studies / short-circuit analysis | Short-Circuit result/evidence surface; network diagram remains SLD-owned |
| 52 | Exact duplicate of ordinal 51 | Duplicate of Studies / short-circuit reference | Excluded from unique-reference coverage; retain archive ordinal for traceability |
| 53 | Compact SLD/network editor with right-side equipment property grid | SLD + Properties Inspector | SLD canvas and PropertiesPanelWidget; compact layout is a reference, not proof of responsive parity |
| 54 | PLC/automation function-block logic diagram | Control / function-block logic | Control workspace and logic authoring; grouped automation/HMI parity remains open |
| 55 | Compact SLD/network editor with right-side equipment property grid | SLD + Properties Inspector | SLD canvas and PropertiesPanelWidget; compare only after rendered GUI capture |
| 56 | IEC 909 Short Circuit Report with faulted-bus duty and branch-contribution tables | Reports / Short-Circuit report artifact | `ReportsWorkspaceView` and Application-published Short-Circuit report document/export projection |
| 57 | Automation function-block diagram with solution explorer, grouped fault logic, signal links and HMI/project navigation | Control / automation logic | Control workspace/read models/Inspector; grouped logic and HMI navigation parity remains open |

### Family ownership summary

- **SLD / network modelling:** 4, 6, 8, 13, 18, 19, 26, 32, 34, 40, 41, 46, 48, 53, 55 (several are hybrids or content-only references).
- **Protection / relay configuration / TCC / coordination:** 3, 5, 12, 15, 16, 17, 19, 25, 28, 29/30, 35/36, 38, 41, 42, 43, 47, 48.
- **Control / ladder / function-block automation:** 1, 11, 14, 33, 44, 49, 54, 57.
- **Studies / transient / short-circuit analysis:** 7, 20, 22, 23, 27, 31, 45, 51/52.
- **Project administration / data reconciliation:** 10, 21, 39.
- **Reports:** 56.
- **Specialist electrical installation/wiring CAD and 3D panel design:** 2, 9, 24, 32, 37, 40, 50.

These groups intentionally overlap for hybrid references. The ledger classifies source material; it does not assert GridForge feature parity.


## SLD family — individual reference-to-surface mapping (source inventory, 2026-12-24)

The earlier family assignment was too broad. The following 10 archive ordinals were individually reopened at full resolution. Only ordinals 4, 6, 8, 13 and 46 are direct SLD application-screen candidates; 26 is an electrical network diagram without an application shell, 24 is a 3D cabinet/panel design with embedded electrical drawings, and 38/44/49 belong to specialist Protection/Control logic editors. Ordinals are the ZIP central-directory image-file order documented above, excluding the folder entry.

| Ordinal | Observed reference content | GridForge surface to compare | Source evidence / current observation | Disposition |
|---:|---|---|---|---|
| 4 | Electrical one-line drawing with a project/navigation pane and analytical inset | Explorer + SLD canvas + contextual results | SLDEditor composes Explorer, Canvas and Inspector; Studies/Results is a separate workspace surface | HYBRID REFERENCE; exact screen correspondence unverified |
| 6 | Dense multi-section network topology with buses, sources and equipment labels | SLD canvas + Explorer + Inspector | SLDEditor; ProjectPanelWidget; PropertiesPanelWidget | SLD MATCH CANDIDATE |
| 8 | Network one-line diagram with dense toolbars and symbol rails | Tool Shelf + SLD canvas + contextual toolbar | ToolShelf; GraphicsView contextual strip; SLDEditor header | SLD MATCH CANDIDATE |
| 13 | Grid-based network schematic with measurement callouts and a top command ribbon | SLD canvas + engineering annotations + Inspector | GraphicsView/SLD projection and PropertiesPanelWidget | SLD MATCH CANDIDATE; ribbon is not assumed equivalent to GridForge shell navigation |
| 24 | 3D electrical cabinet/panel design environment with embedded electrical drawings and equipment panes | 3D/panel-design specialist surface; embedded drawing only as contextual SLD content | No direct 3D cabinet workbench is evidenced by the reviewed SLD source surfaces | RECLASSIFIED; NOT A DIRECT SLD SCREEN |
| 26 | Dense annotated electrical network one-line with operating values and a highlighted network region; no application shell or visible tool palette | SLD canvas and engineering annotation projection | GraphicsView / SLD semantic projection | ELECTRICAL CONTENT REFERENCE ONLY; no UI-shell comparison can be inferred |
| 38 | Dark Protection Logic engineering editor with function list, logic statements, edit pane and element lookup | Protection Logic authoring surface | Protection workspace / logic authoring source, not SLDEditor | RECLASSIFIED TO PROTECTION LOGIC; NOT SLD |
| 44 | PLC function-block logic diagram with function blocks, signal links and project navigation | Control/automation function-block editor | Control logic authoring surface, not SLDEditor | RECLASSIFIED TO CONTROL LOGIC; NOT SLD |
| 46 | Single equipment/feeder diagram with a right-side engineering property grid | SLD canvas + Properties Inspector | PropertiesPanelWidget provides scrollable engineering parameters and specialized editors | STRONG INSPECTOR MATCH CANDIDATE |
| 49 | PLC/function-block programming canvas with block catalogue, signal connections and I/O endpoints | Control/automation logic editor and function catalogue | Control logic authoring surface, not Project/Equipment Explorer + SLD | RECLASSIFIED TO CONTROL LOGIC; NOT SLD |

### Ordinal corrections and explicit exclusions

The following ordinal corrections supersede stale examples in earlier matrix notes; all ordinals use ZIP image-file order with the folder entry excluded:

- 10 is the ETAP Merge & Sync Wizard; 31 is transient-stability result inspection. Do not swap project merge administration with Study results.
- 27 is the multi-panel analytical dashboard; 40 is a 3D cabinet/panel-design environment.
- 39 is User Manager / role administration; it is not a 3D cabinet workspace.
- 56 is the IEC 909 Short Circuit Report artifact; 29/30 are the exact duplicate ETAP TCC + one-line reference.
- 19 is a breaker-properties view over an SLD with ANSI protection settings; it is a Protection + SLD hybrid, not a 3D panel workspace.
- 50 is an electrical control/wiring schematic with contact/coil symbols; it is not a TCC comparison.
- 24, 32 and 40 are the 3D cabinet/panel-design references; embedded one-lines remain contextual SLD content.
- Exact duplicate pairs are 29/30, 35/36 and 51/52. Each pair contributes one unique visual reference, while both archive ordinals remain in this ledger.
- 2 and 37 are specialist electrical wiring CAD; 9 is electrical installation design. These are not direct evidence of GridForge Control/Ladder or SLD feature parity.
- 15 and 38 are Protection Logic editors; 11, 14, 33, 44, 49, 54 and 57 are Control/PLC/automation logic references. Function-block and HMI parity must remain explicit gaps unless supported by GridForge source.

### Source-level surface findings (not yet GUI discrepancies)

1. **Tool Shelf initialization defect — corrected from source review:** ui/editors/common/tool_shelf.py::ToolShelf.__init__ now resolves canonical StyleTokens immediately after QWidget initialization, before reading either minimum-width token. The later duplicate assignment in that constructor was removed. Source fetch-back confirms ordering; runtime verification remains deferred.
2. **Explorer search is split across two surfaces:** ProjectPanelWidget builds the project/equipment/document hierarchy tree without a search control; EquipmentPanelWidget separately provides equipment catalogue search and category filtering. Compare whether the intended Explorer experience needs a unified search affordance; do not introduce duplicate search/registry authority without a demonstrated requirement.
3. **Inspector is materially implemented in source:** PropertiesPanelWidget realizes the logical PropertiesPanel, uses a scrollable parameter form, specialized transformer/CT/PT-CVT/phase-domain editors, validation feedback and command-backed Apply/Commit actions. Its visual density, section hierarchy and visible field completeness require actual GUI comparison.
4. **Diagnostics is materially implemented in source:** MessagesPanelWidget has message search, severity/stream/source filters, bounded results, navigation action and feedback. No SLD reference in this family clearly depicts a directly equivalent diagnostic/message panel; visual acceptance therefore needs a separate product screenshot and explicit design criteria.
5. **Four-region composition is present in source:** SLDEditor composes Tool Shelf, Explorer, Canvas and Inspector in a horizontal splitter; Tool Settings and Overlay are nested regions; Messages/Diagnostics is a separate lower region. Source defaults include minimum widths/heights and initial splitter sizes. Their real proportions, clipping and independent resizing cannot be judged from source alone.

### Concrete discrepancy / correction log

| ID | Surface | Finding | Evidence | Impact | Required action | Status |
|---|---|---|---|---|---|---|
| SH11-SLD-SRC-01 | Tool Shelf | StyleTokens local was read before assignment in ToolShelf.__init__ | ui/editors/common/tool_shelf.py: resolve_style_tokens() now runs immediately after QWidget initialization, before either minimum-width token is read | Prevents the unbound-local access during ToolShelf construction | Moved canonical token resolution to the start of __init__; removed the later duplicate assignment; source fetch-back confirms ordering. Runtime verification remains deferred | SOURCE CORRECTED; RUNTIME VERIFICATION DEFERRED |
| SH11-SLD-VIS-01 | Explorer | Project hierarchy tree has no search control; equipment catalogue search is a separate tab/surface | ProjectPanelWidget vs EquipmentPanelWidget in ui/panels/default_panels.py | Search affordance may be fragmented compared with reference 49 | Compare actual Explorer tab composition and intended search scope before any UI change | SOURCE FACT; GUI DISCREPANCY UNCONFIRMED |
| SH11-SLD-VIS-02 | Inspector | Source provides broad, scrollable engineering forms and specialist sub-editors | PropertiesPanelWidget in ui/panels/default_panels.py | Risk of long-form density/section navigation; no verified visual defect yet | Compare actual selected Bus/Transformer/CT/PT-CVT views against refs 24/46 | GUI COMPARISON REQUIRED |
| SH11-SLD-VIS-03 | Diagnostics | Messages panel is searchable/filterable/navigable, but no clearly equivalent SLD reference panel is present | ui/panels/messages_panel.py; SLD family originals | Cannot infer placement/visibility/readability from references alone | Capture actual SLD+Messages screen when GUI acceptance is authorized | GUI COMPARISON REQUIRED |
| SH11-SLD-VIS-04 | Four-region layout | Source defines splitter minima and defaults, but no screenshot proves actual width allocation, clipping or restoration | ui/editors/sld/sld_editor.py | Potential compact-width/working-canvas trade-off remains unknown | Compare real window at target sizes; preserve user splitter geometry | GUI COMPARISON REQUIRED |

Tool Shelf source defect SH11-SLD-SRC-01 has since been corrected and fetch-back verified. This Explorer/Inspector/diagnostics pass found no additional source defect that justifies a speculative UI change. The SLD visual comparison remains incomplete until current GridForge screenshots can be compared with the original images.

## Comparison protocol and boundaries

1. Establish the exact GridForge screen/workspace corresponding to each reference image; do not infer a one-to-one match from broad visual similarity.
2. Compare information hierarchy, region allocation, density, typography, spacing, control affordances, table/chart readability, and diagnostics placement.
3. Record each discrepancy with reference ordinal, actual source path/class, observable difference, engineering impact, proposed presentation-only correction, and acceptance evidence.
4. Do not copy third-party logos, product identity, or proprietary visual branding.
5. Do not change splitter geometry, user-resized dimensions, engineering behavior, data contracts, chart sampling, playback timing, or control routing merely to imitate a reference.
6. Make source corrections only when a concrete discrepancy is tied to an identified GridForge screen.
7. Keep SH-11 PARTIAL until the mapped screen comparisons and authorized GUI acceptance are complete.

## Explicit limitations

- This matrix is a preliminary classification of all unique reference images, not proof that each has been matched to an exact GridForge screen.
- Contact-sheet inspection does not support pixel-level assessment or reading small labels. Open individual originals for detailed comparison as each screen is reviewed.
- No GUI was launched and no screenshots of the current GridForge application were captured.
- No tests, imports, compilation, lint, CI/workflows, startup/runtime or numerical checks were performed.


## Explorer / Equipment Library / Inspector source reconciliation (2026-12-24)

Reviewed current source in `ui/panels/default_panels.py`, `ui/panels/messages_panel.py` and `ui/editors/sld/sld_editor.py` against the mapped reference candidates.

| Surface | Source-level observation | Concrete discrepancy established? | Decision |
|---|---|---|---|
| Project Explorer | Read-only project hierarchy groups network equipment by type, includes project-owned documents and study cases, synchronizes equipment selection with canonical SLD selection, and activates exact document identities through the navigator. It intentionally has no independent text-search control. | No. The absence of a tree filter is a source fact, not evidence that the reference requires one. | Keep separate from catalogue search until the target interaction is confirmed. |
| Equipment Library | Canonical catalogue search filters name, category, equipment type and tool identity; category selector narrows the same catalogue; list activation selects the registered creation tool; drag payload carries only stable equipment type. | No. Search and category filtering already exist on the catalogue surface. | Preserve catalogue ownership and avoid duplicating search/index logic in Project Explorer. |
| Properties Inspector | Scrollable engineering form; specialist transformer, CT secondary/transient, PT/CVT secondary and phase-domain editors; annotation and symbol review sections; validation/commit diagnostics; Apply/Commit, Commit Network and batch edit actions. | No GUI-visible defect can be established from source alone. | Do not restructure fields, invent tabs or hide specialist editors without screenshot evidence and engineer acceptance. |
| Messages / diagnostics | Search, severity/stream/source filters, message list, navigation action, feedback and visible count; separately exposed SLD region. | No directly equivalent reference in the direct SLD image set. | Require an actual GridForge SLD+Messages capture and acceptance criteria before repositioning or restyling. |
| SLD region composition | Four-column body uses Tool Shelf, Explorer, dominant Canvas and Inspector; nested vertical splitters host Tool Settings and Overlay; Messages and Status are separate lower regions. Initial/default sizes are applied through deferred geometry-aware preference logic and user-resized sizes are retained. | No further source defect established in this pass. | Preserve splitter geometry and user preference behavior. Compare actual rendered dimensions only during authorized GUI acceptance. |

**Disposition:** source inventory complete for these five surfaces at the class/composition level. The separate Explorer and Equipment Library search surfaces are intentional architectural boundaries unless the product interaction specification says otherwise. No further code changes made in this pass. SH-11 remains PARTIAL; visual discrepancies and GUI acceptance remain open.


## SH-11 remaining shell/editor layout token reconciliation — 2026-12-24

A further static source pass identified remaining non-zero layout constants on active engineering surfaces and aligned them with the existing StyleTokens resolver without changing their effective dimensions:

- `ui/panels/element_list_panel.py`: Element List panel margins now use the shared small-spacing token.
- `ui/editors/sld/sld_document_tabs.py`: document-tab margins and inter-control spacing now use compact/extra-small spacing tokens.
- `ui/editors/common/editor_host.py`: reusable EditorRegionFrame inset now uses the shared extra-small spacing token; the host's intentional zero-margin stack remains unchanged.
- `ui/canvas/canvas_composition.py`: SLD canvas header inset and spacing now use shared medium/dense spacing tokens; zero-margin canvas root and splitter geometry remain unchanged.
- `ui/styling/style_tokens.py`: added compact (2 px) and dense (5 px) semantic spacing values so existing tab/header dimensions are preserved exactly.

These are source-consistency corrections, not claims of visual match. Shell header spacing and other remaining numeric values were not changed where the composition contract or evidence did not justify a change. The 57-image matrix remains a reference inventory, not a pixel-level screen match. SH-11 remains PARTIAL pending individual reference-to-rendered-screen comparison and authorized GUI acceptance.

Source fetch-back only; no tests, imports, compilation, lint, CI/workflows, startup/runtime, GUI or numerical checks were run.


## SH-11 remaining command chrome and control-density token reconciliation — 2026-12-24

A further source pass aligned additional active UI surfaces with the canonical StyleTokens resolver while preserving their current effective dimensions:

- `ui/plugins/shell_plugin.py`: application-header horizontal/vertical insets and spacing use shared header/extra-small spacing tokens.
- `ui/phase_domain/phase_domain_conductor_panel.py`: conductor-inspector vertical inset uses the shared extra-small spacing token.
- `ui/control/control_tool_palette.py`: Control tool buttons use the existing semantic control-height token.
- `ui/plugins/toolbar_plugin.py`: toolbar minimum/maximum heights use new semantic 34 px/42 px tokens.
- `ui/dialogs/command_palette.py`: Command Palette and Getting Started minimum widths use separate semantic 620 px/680 px tokens.
- `ui/styling/style_tokens.py`: added toolbar min/max height and the two dialog minimum-width tokens; existing dimensions remain unchanged.

This completes the identified source-level token migration for these surfaces. It does not prove responsive behavior or visual equivalence. The 57-image archive remains a reference inventory; the three exact duplicate pairs remain excluded from unique-screen counts. SH-11 remains PARTIAL pending actual GridForge screenshot capture, individual reference-to-screen comparison and authorized GUI acceptance.

Source fetch-back only; no tests, imports, compilation, lint, CI/workflows, startup/runtime, GUI or numerical checks were run.


## Control reference-to-source reconciliation — source-only pass (2026-12-25)

The Control family is mapped to the current Control presentation implementation, not to an assumed screenshot match. The archive ordinals in the family row above include ladder, function-block, logic-network and execution/monitoring references; individual originals must be opened at full resolution before claiming label-level or pixel-level correspondence.

| Reference group | Observed content at inventory level | GridForge source surface | Source disposition |
|---|---|---|---|
| Ladder/logic authoring (2, 18, 35) | Ladder rungs and logic-network canvas | `ui/control/control_workspace.py`, ControlCanvas and Control tool palette | Source composition exists; no rendered equivalence claimed |
| Function-block authoring (32, 52) | Function-block / connected logic authoring | Control workspace, canonical Control tool definitions and editor-scoped action routing | Source ownership is present; exact reference-to-tool correspondence remains to be established from full-resolution originals |
| Control editor/monitoring (1, 11, 14, 15, 20, 42, 47, 54) | Control diagrams, settings/monitoring and mixed engineering views | `ui/control/control_workspace.py`, `control_toolbar.py`, `control_tool_palette.py`, `control_inspector.py`, `control_surface_host.py`, `ui/panels/transient_result_view.py` where execution results are represented | Source inventory mapped; mixed/hybrid references must not be treated as one Control screen without screen identity evidence |

### Control source findings and corrections

- The Control workspace already composes its canvas, Explorer, Inspector, status, cycle-time and scheduler inputs, read-only execution report, structured diagnostic list and diagnostic navigation action.
- The Control toolbar, tool palette, Inspector/canvas bounds, scheduler/navigation row spacing and toolbar dimensions already use the canonical StyleTokens / StyleManager presentation authority.
- Four remaining local dimensions were found in `ui/control/control_workspace.py`: cycle-time input max width 120 px, scheduler-period input max width 100 px, execution-report max height 190 px and diagnostic-list max height 110 px. Added semantic tokens with those exact defaults and migrated the four consumers. This is presentation-only; no scheduler interval, execution timing, diagnostic ordering, focus order, data, command or ownership behavior changed.
- Intentional zero-margin composition roots and the Control workspace's existing splitter geometry remain unchanged. No new style/token authority was introduced.

**Disposition:** Control source-level dimension reconciliation for these four identified values is complete and fetch-back verified. The source inventory does not establish visual equivalence, clipping behavior or responsive behavior. Individual full-resolution reference comparison and GUI acceptance remain deferred under the source-only restriction. SH-11 remains PARTIAL.


## Protection, Studies and Reports — source-to-reference reconciliation (2026-12-25)

This pass compares each reference family with the current source composition. It does not claim rendered equivalence. The archive ordinals are unique-reference identifiers except where the exact duplicate-pair note applies.

| Reference family / ordinals | Source surface and composition reviewed | Source finding | Disposition |
|---|---|---|---|
| Protection settings / relay tables / coordination curves — 3, 5, 9, 12, 16, 17, 27, 28, 34, 41, 45, 51 (51/52 are an exact duplicate pair) | `ui/protection/protection_workspace.py`; `ui/protection/protection_engineering_panels.py`; Protection Function Authoring, ANSI catalogue and coordination/TCC composition within the current Protection UI source | Protection workspace minimum canvas height uses `protection_canvas_min_height_px`; Inspector/form spacing uses canonical `space_sm_px`; TCC chart and coordination plot use named 260 px / 280 px tokens. No remaining non-zero layout spacing or chart-height literal was found in the two principal Protection composition modules inspected. | SOURCE INVENTORY RECONCILED; no speculative geometry changes. Individual visual comparison remains open. |
| Study result / transient analytical plots — 7, 23, 43 | `ui/workspace/engineering_workspace_tabs.py`; `ui/panels/transient_result_view.py`; `ui/panels/study_cases_panel.py` | Results, archive, comparison, execution catalog and report layouts already use shared spacing. Power-flow/transient charts and transient boundary table already use named height tokens. Four remaining Study Case authoring list/event dimensions were found and migrated to semantic tokens with their original values (three 100 px maximum heights; one 92 px minimum height). | SOURCE DIMENSION CORRECTION INTEGRATED; no result data, study semantics, playback or interaction changes. |
| Project/library/result/report views — 10, 21, 25, 30, 33, 36, 37, 48, 53 | `ReportsWorkspaceView` and supporting result/catalogue composition in `ui/workspace/engineering_workspace_tabs.py`; Study Case authoring in `ui/panels/study_cases_panel.py`; shared Project/Equipment/Properties panels in `ui/panels/default_panels.py` | Engineering Reports is a ReportsWorkspaceView within the shared workspace-tabs module, not a separate `ui/reports/reports_workspace_view.py` file. Its layout and report action rows already use canonical StyleTokens. Project/Equipment/Properties and commit-diagnostic surfaces also use shared tokens. | SOURCE INVENTORY RECONCILED; no further source discrepancy justified a code change in report composition. Report lineage/retention and functional lifecycle are separate workstreams, not visual-token findings. |

### Study Case source correction details

`ui/panels/study_cases_panel.py` now consumes four new StyleTokens while preserving existing effective dimensions: Protection scenario list maximum height 100 px; Protection coordination list maximum height 100 px; phase-domain fault list maximum height 100 px; transient-event list minimum height 92 px. The token defaults live in the existing `StyleTokens` dataclass and are resolved through the existing StyleManager path. No second style authority was added.

### Source-only acceptance boundary

Protection and Reports source composition is already tokenized in the inspected regions; absence of another local spacing/height literal is not evidence of visual equivalence. The 57-image archive must still be opened per original at full resolution for label-level correspondence, and the corresponding GridForge screens cannot be visually accepted until a merged, authorized GUI build is available. SH-11 remains PARTIAL.


## Full-resolution individual reference reconciliation — Protection / Studies / Reports (2026-12-25)

The following classifications were checked against the individual full-resolution originals extracted from `57-images.zip`. Ordinals refer to the archive's image-entry order (folder entry excluded). These are reference classifications and source-surface mappings, not rendered GridForge comparisons.

### Protection references

| Ordinal | Original reference content | GridForge source surface to compare | Reconciliation / boundary |
|---:|---|---|---|
| 3 | Protection/transmission-system evaluation table over an SLD, with adjacent characteristic plots | `ui/protection/protection_workspace.py`; `ui/protection/protection_engineering_panels.py`; SLD workspace only for the underlying one-line | Hybrid Protection + SLD + results reference; do not treat as one Protection canvas. |
| 5 | Feeder/relay one-line with time-current coordination curves and callouts | Protection coordination/TCC panels; SLD canvas for the feeder one-line | Protection coordination reference; feeder drawing remains SLD-owned. |
| 12 | Motor protection evaluation table beside a time-current curve | Protection workspace and engineering evaluation/TCC panels | Strong Protection evaluation/coordination candidate. |
| 16 | Transformer protection evaluation table and transformer relay coordination plot | Protection workspace, transformer protection evaluation panel and TCC/coordination plot | Strong Protection candidate; transformer electrical diagram is contextual, not a new Control screen. |
| 17 | Feeder relay coordination curves, device manager and settings table over a one-line | Protection coordination/TCC panels and Protection Inspector; SLD for one-line | Hybrid Protection + SLD; device settings and curve are Protection-owned. |
| 28 | Dark one-line beside relay settings / device table | Protection settings/Inspector and SLD canvas | Hybrid Protection + SLD; theme match cannot be inferred from the reference alone. |
| 35 | Protection study authoring with faulted one-line, study inputs, diagnostics and TCC result | Protection workspace, scenario/function authoring, coordination plot and diagnostic surfaces | Strong integrated Protection workflow reference. |
| 36 | Exact duplicate of ordinal 35 | Same surfaces as ordinal 35 | Duplicate; counted once for distinct-reference coverage. |
| 54 | Breaker properties dialog with main, selectivity and ground-protection curve tabs | Protection equipment/function properties and TCC plot surfaces | Protection configuration reference; do not map the entire dialog to the generic SLD Inspector. |

### Study and analysis references that must not be misclassified as Protection

| Ordinal | Original reference content | GridForge source surface to compare | Reconciliation / boundary |
|---:|---|---|---|
| 7 | Transient-stability analysis configuration, signal/event tables and phasor plot | Study Case authoring, transient-stability result and signal/plot surfaces in `ui/panels/study_cases_panel.py`, `ui/panels/transient_result_view.py`, and `ui/workspace/engineering_workspace_tabs.py` | Study authoring/results, not Protection coordination. |
| 9 | Project study report with results table and embedded protection/coordination plot | `ReportsWorkspaceView` in `ui/workspace/engineering_workspace_tabs.py`; Protection TCC only as an embedded result | Report/result composition with an embedded Protection plot; not a Protection workspace reference. |
| 27 | Multi-panel study-analysis environment: PV curve, multiple transient response plots, voltage-stability scatter plot and network/voltage-stability overview | Study results, Power Flow/voltage-stability plot projections, transient result view and study navigation in `ui/workspace/engineering_workspace_tabs.py` / `ui/panels/transient_result_view.py` | Multi-discipline Studies dashboard reference. Includes distinct analysis panes; it is not a single Protection coordination view and does not prove GridForge has the same plot suite. |
| 31 | Transient Stability Result Analysis Mode with time-window/contingency identity, signal result table and polar signal plot | `ui/panels/transient_result_view.py` and transient result projections in `ui/workspace/engineering_workspace_tabs.py` | Direct transient result-inspection reference; current GridForge source provides signal/event/provenance inspection, but exact polar plot and table parity is not established. |
| 45 | Transient Stability time-step results column plot with selectable horizontal/vertical variables and generator speed trace | `ui/panels/transient_result_view.py` | Direct transient time-series plot reference. GridForge source has a signal selector and time-series chart; the reference's variable-axis/column-plot configuration parity is not established. |
| 21 | NetPM Projects administration page with project GUID, path, lifecycle status (Active/Archived/Inactive), registration/upload timestamps, users and project-level Archive/Activate/Deactivate actions | Project management / project lifecycle administration surfaces; not `ReportsWorkspaceView` | Project administration reference, not a report or Study execution catalogue. Do not map project lifecycle actions to execution archive controls. |
| 46 | Substation one-line editor with project/device hierarchy and right-side project/equipment properties and mapping table | SLD canvas, Project/Equipment Explorer and Properties Inspector | Direct SLD + Inspector candidate, not Reports or Study Results. |

| 23 | Transient Stability Study View with network one-line, generator operating annotations, and separate generator electrical-power and impedance plots | `ui/workspace/engineering_workspace_tabs.py` and `ui/panels/transient_result_view.py`, with SLD projection for the network | Hybrid Studies + SLD reference; distinct plots are Study-owned and the network one-line remains SLD-owned. |
| 43 | Protection coordination workspace showing a feeder one-line, multi-device TCC plot, fault-type results matrix and Protection Coordination Assistant | Protection coordination/TCC panels and SLD canvas for the feeder | Protection reference, not a general Studies/Reports dashboard. |
| 56 | IEC 909 Short Circuit Report with faulted-bus duty tables, branch contributions and breaker interrupting-current columns | `ReportsWorkspaceView` and Application-published Short-Circuit report document/export projection | Direct report artifact reference. The report is a rendered/exported document, not an interactive Study workspace; exact PDF/page-layout parity remains unproven. |

### Other explicit classification exclusions

- Ordinal 41 is a detailed protection coordination/evaluation screen with protection results and relay/device evidence; classify it under Protection rather than Control logic.
- Ordinals 35 and 36 are byte-identical duplicate references; ordinal 36 must not inflate distinct Protection reference coverage.
- Ordinals 51 and 52 are also byte-identical duplicates (already recorded in the archive inventory); only one contributes to unique-reference coverage.
- The source paths above identify the GridForge implementation surfaces to inspect. They do not prove the reference's vendor-specific features, labels, toolbar structure, data density or theme are implemented identically.

**Protection / Studies / Reports disposition:** individual reference content and ownership boundaries are now mapped for the listed candidates. Source composition is reconciled to the corresponding GridForge workspace classes. Remaining work is per-control semantic correspondence where reference details are legible, then actual GUI comparison after PR #1696 is merged and the user authorizes runtime inspection. SH-11 remains PARTIAL.


## Full-resolution SLD candidate correction (2026-12-25)

The 10 previously assigned SLD candidates were reopened individually at full resolution. The former mapping over-assigned four images to SLD and misidentified several screen families. The corrected table above now records:

- Direct SLD application-screen candidates: 4 (CAD one-line + project tree + analytical inset), 6 (two network one-lines), 8 (ETAP network one-line with tool rails), 13 (annotated one-line plus project/system toolbars), and 46 (one-line with a right-side equipment/property grid).
- Electrical content but not a complete application-screen reference: 26 (annotated one-line drawing with operating values; no app shell).
- Related 3D panel design, not a direct SLD editor: 24.
- Specialist Protection Logic editor: 38.
- Specialist PLC/function-block editors: 44 and 49.

Consequently, ordinal 49 is not evidence for a Project Explorer + SLD + Equipment Library composition; ordinal 44 is not evidence for a dark SLD/result-table composition; ordinal 38 is not evidence for multi-window SLD/results; and ordinal 24 is not evidence for a compact/mobile SLD. The earlier source mappings for those four are superseded by this correction. No GridForge UI feature is inferred from a vendor reference alone. SH-11 remains PARTIAL pending detailed semantic control correspondence and eventual GUI acceptance.


## Control reference-to-source reconciliation — full-resolution candidate correction (2026-12-25)

The previous Control family candidate list included electrical one-lines, short-circuit analysis and Protection coordination screenshots. Reopened candidate images at full resolution and corrected the family assignment.

| Ordinal | Original reference content | GridForge source surface | Source comparison and disposition |
|---:|---|---|---|
| 1 | PLC ladder program with contact/coil palette, rung canvas and program navigation | `ui/control/control_workspace.py`; `ui/canvas/control_canvas.py`; `ui/control/ladder/ladder_projection.py`; Control tool palette and Inspector | DIRECT CONTROL/LADDER REFERENCE. GridForge source has a first-class LadderView/ControlCanvas; individual component palette and rung interaction are source-owned. |
| 11 | Logic Designer canvas with function blocks, signal lines, logic network and editing toolbar | Control workspace / ControlCanvas / LadderProjection | CONTROL LOGIC REFERENCE. Compare logic authoring semantics; do not claim function-block parity solely from a ladder projection. |
| 14 | PLC programming environment with variables table, code/function-block editor and component catalogue | Control workspace, Inspector and palette | CONTROL PROGRAMMING REFERENCE. Variable/code panes are not assumed to exist in the current ladder workspace; record as source-parity gap until specific implementation is found. |
| 44 | PLC function-block diagram with project tree, connected blocks and editor tabs | Control workspace and Control logic authoring surface | DIRECT CONTROL/FUNCTION-BLOCK REFERENCE. Source ownership maps to Control, but a dedicated function-block editor is not established by the inspected ControlCanvas source. |
| 49 | PLC function-block programming canvas with block catalogue, signal connections and I/O endpoints | Control workspace and Control logic authoring surface | DIRECT CONTROL/FUNCTION-BLOCK REFERENCE. Function-block catalogue/editor parity remains unproven; do not map to SLD Explorer or Equipment Library. |
| 57 | Automation engineering function-block diagram with solution explorer, grouped fault logic, signal links and HMI/project navigation | Control workspace, Control read models, Control Inspector and diagnostics | CONTROL/AUTOMATION REFERENCE. The grouped logic/HMI navigation is not assumed to be implemented by the ladder canvas; specific parity remains open. |

### Removed from the former Control candidate list

- 2 is an electrical wiring/terminal schematic CAD editor, not a Control ladder workspace.
- 15 is a protection-function/SCL catalogue with protection scheme drawing; reassign to Protection.
- 18 is an electrical one-line editor with system toolbar and symbol rail; reassign to SLD.
- 20 is a short-circuit analysis diagram with remote voltage/current and fault-bus annotations; reassign to Studies/Short-Circuit.
- 32 is a combined electrical one-line and 3D cabinet/panel design environment; reassign to SLD + specialist 3D panel design, not Control.
- 35 and 36 are exact duplicate Protection study/TCC workbench screenshots; count once under Protection.
- 42 is an annotated electrical protection one-line with relay/overcurrent indications; reassign to Protection/SLD hybrid.
- 47 is a feeder one-line with TCC curves and protection study ribbon; reassign to Protection.
- 52 duplicates ordinal 51 and shows a short-circuit device-duty result over an electrical one-line; reassign to Studies/Short-Circuit and count once.

**Control disposition:** direct Control reference candidates are 1, 11, 14, 44, 49 and 57. Source-level Control/Ladder composition is confirmed for the ladder workflow. Function-block, variables/code-pane and grouped automation/HMI parity are not established by the current LadderView source and remain explicit source-parity questions; no new editor has been invented from a reference screenshot. SH-11 remains PARTIAL.


## Full-resolution Studies and Reports candidate correction (2026-12-25)

Reopened the relevant originals individually at full resolution. The earlier mapping incorrectly assigned ordinal 9 to ReportsWorkspaceView and ordinal 21 to the Study execution catalogue. Their corrected ownership is electrical installation design and project administration respectively.

- Studies: 7 (transient-stability authoring/configuration and signal/phasor analysis), 23 (transient-stability network view with separate generator power/impedance plots), 27 (multi-panel voltage-stability/transient/network analysis), 31 (transient result table and polar plot), 45 (transient time-step variable plot). These map to Study authoring/result surfaces; embedded SLD drawings remain SLD-owned.
- Protection: 43 is a Protection coordination workbench with feeder one-line, TCC plot, fault-type result matrix and coordination assistant. It is not a generic Study dashboard.
- Reports: 56 is an IEC 909 Short Circuit Report artifact with faulted-bus duty and branch-contribution tables. Map it to the published Short-Circuit report document/export surface in `ReportsWorkspaceView`; do not treat it as an interactive Study workspace.
- Ordinal 9 is an electrical installation design workspace with schedules and cable/protection intersection graph, not a Study report.
- Ordinal 21 is NetPM project administration (project identity, path, status and lifecycle actions), not the Reports execution catalogue.
- Ordinal 46 is an SLD/project/device hierarchy and properties screen, not a Study/Report view.

The current GridForge Reports source is `ReportsWorkspaceView` in `ui/workspace/engineering_workspace_tabs.py`; its report catalogue, document selection and export action are source-confirmed. The report document builder `core/application/report_document.py` includes a Study-result report wrapper that retains source revision and execution identity and wraps an existing lossless Study export without rerunning/recalculating it. The IEC 909 reference's exact page layout, table pagination and printable export parity are not established by these source facts. No visual equivalence is claimed.

**SH-11 remains PARTIAL:** reference ownership and source mapping corrected; individual UI control parity and authorized GUI acceptance remain open.


## SH11-PROTECTION-SRC-07 — Function-to-binding and commissioning navigation (2026-12-25)

**Status:** SOURCE CORRECTED; STATIC FETCH-BACK PENDING; VISUAL ACCEPTANCE OPEN.

Added an accessible "Review Measurement Bindings & Commissioning" action to the Protection function Inspector. The action routes the selected canonical Protection element identity to the existing Measurement Bindings Inspector, selects that exact eligible function in its existing Application-read-model-backed selector, and opens the existing Measurement Bindings tab. Existing persisted binding inventory and commissioning evidence remain the destination; no duplicate evidence view or authority was introduced. Navigation reports when no eligible physical CT/PT/CVT input is currently available.

The route is a presentation-only callback owned by the Protection workspace and is detached when the Inspector is disposed. It does not mutate configuration, create bindings, commission instruments, change validation/eligibility, or alter persistence and command routing. SH-11 visual acceptance remains open pending rendered reference comparison and authorized GUI inspection.


Follow-through correction: the route remains available for selected functions even when they have no editable typed settings, because measurement provenance is independent of setting editability. The binding editor's eligibility projection now accepts either CT/current or PT/CVT/voltage channel pairs, rather than incorrectly limiting the function list to voltage channels. This aligns the existing editor's selectable-function filter with its CT/PT/CVT input matching behavior; it does not alter commissioning or protection decision eligibility.

## SH11-PROTECTION-SRC-08 — Selected binding commissioning evidence detail (2026-12-25)

**Status:** SOURCE UPDATED; STATIC FETCH-BACK PENDING; VISUAL ACCEPTANCE OPEN.

The persisted CT/PT/CVT binding inventory now has a read-only evidence detail region driven by the selected inventory row. It displays the exact binding, Protection element/RelayInput, physical instrument/channel, signal/quantity/phase and commissioning record identity. Schema-v2 records expose stored primary/secondary ratings and canonical units, recorded ratio, polarity, commissioned phase/sequence, source endpoint identity/role, revision and recorded entry display units. Schema-v1 is explicitly identified as LEGACY-UNQUALIFIED and does not display inferred rating/unit values; unsupported/malformed schema metadata is identified as INVALID; missing records are NOT COMMISSIONED.

This is a projection of existing persisted binding metadata only. It does not qualify evidence, convert stored values, rewrite legacy records, change commissioning eligibility, or alter Application commands/persistence. Visual acceptance remains open pending rendered reference comparison and authorized GUI inspection.


SRC-08 follow-through: when the function-to-binding route opens the existing Measurement Bindings Inspector, it now selects the first persisted binding belonging to that exact Protection element, causing its commissioning evidence detail to appear immediately. If no persisted binding exists for the selected function, the detail region explicitly says so and directs the engineer to create an explicit CT/PT/CVT binding first. The inventory remains selectable for other RelayInputs/bindings; no automatic binding creation or commissioning occurs.

## SH11-PROTECTION-SRC-09 — Malformed commissioning metadata diagnostics (2026-12-25)

**Status:** SOURCE CORRECTED; STATIC FETCH-BACK PENDING; VISUAL ACCEPTANCE OPEN.

The selected-binding evidence summary now distinguishes absent commissioning evidence from malformed persisted metadata. A missing `instrument_commissioning` key remains NOT COMMISSIONED; a non-mapping binding metadata value or a present non-mapping commissioning record is shown as INVALID, with no attempt to coerce or reinterpret the original value. The commissioning editor's schema-v2 display-unit metadata read now tolerates malformed nested metadata by using the explicit default display units rather than raising during presentation.

This is a read-only diagnostic/presentation correction. It does not repair, rewrite, qualify, convert or discard persisted evidence, and does not change commissioning eligibility, validation, Application commands or persistence. CT A/A, PT/CVT V/V and schema-v1 LEGACY-UNQUALIFIED policy remain unchanged. Static fetch-back only; no tests/imports/compilation/lint/CI/workflows/startup/runtime/GUI/numerical checks. Visual acceptance remains open.


## SH11-PROTECTION-SRC-10 — Schema-v2 commissioning field integrity diagnostics (2026-12-25)

**Status:** SOURCE UPDATED; STATIC FETCH-BACK PENDING; VISUAL ACCEPTANCE OPEN.

The selected-binding evidence detail now performs a read-only structural inspection of schema-v2 commissioning fields before describing them as structurally valid. It checks required non-empty identities/revision, finite positive primary and secondary ratings and ratio, ratio consistency, CT=A/A or PT/CVT=V/V canonical unit fields, instrument-family-compatible polarity, supported phase/sequence, and mapping shape for record metadata and optional entry-display-unit metadata. Each detected issue is displayed explicitly and the record is labeled INVALID rather than commissioned. Structurally valid records are still described only as read-only persisted evidence; this display does not establish live binding/channel qualification.

No persisted value is modified, normalized, inferred, repaired or converted. Schema-v1 remains LEGACY-UNQUALIFIED. No commissioning eligibility, engineering validation, protection execution, Application command or persistence semantics changed. Static fetch-back only; no tests/imports/compilation/lint/CI/workflows/startup/runtime/GUI/numerical checks. Visual acceptance remains open.


## SH11-PROTECTION-SRC-11 — Inventory commissioning status contract parity (2026-12-25)

**Status:** SOURCE UPDATED; STATIC FETCH-BACK PENDING; VISUAL ACCEPTANCE OPEN.

The persisted Protection Measurement Bindings inventory now uses the canonical `ProtectionInstrumentCommissioning.from_dict` contract when classifying schema-v2 records. A schema-v2 version marker alone no longer produces a misleading `COMMISSIONED` label: the inventory reports `SCHEMA-V2-STRUCTURALLY-VALID` only when the immutable record contract accepts all required fields, canonical CT A/A or PT/CVT V/V units, finite positive ratings and ratio consistency, compatible polarity/phase, and metadata shape. Contract rejection is shown as `INVALID`; schema-v1 remains `LEGACY-UNQUALIFIED`; absent evidence remains `NOT COMMISSIONED`.

This remains a structural persisted-evidence classification, not proof that the live binding and MeasurementChannel currently agree. The selected evidence detail continues to show its separate warning that live binding/channel qualification is not established by this display. No persistence, evidence, commissioning, conversion, validation, execution or Application command semantics changed. Static fetch-back only; no tests/imports/compilation/lint/CI/workflows/startup/runtime/GUI/numerical checks. Visual acceptance remains open.


## SH11-PROTECTION-SRC-12 — Live commissioning correlation (2026-12-25)

**Status:** SOURCE UPDATED; STATIC FETCH-BACK PENDING; VISUAL ACCEPTANCE OPEN.

The selected binding's read-only commissioning detail now correlates structurally valid schema-v2 evidence against the active project's current read models. It checks the current instrument's supported CT/PT/CVT family and the canonical commissioning contract's binding, instrument, channel, ratio, source endpoint/terminal or Bus attachment, measurement family, CT primary-side association, channel identity/source, phase/sequence, signal type, canonical secondary unit and polarity.

A missing active-project instrument or channel, or any mismatch, is displayed as a live mismatch rather than being conflated with persisted-record structural validity. If project activation changed, live correlation is withheld until refresh. Schema-v1 remains legacy-unqualified; malformed schema-v2 remains invalid; neither is upgraded by this presentation.

The implementation is read-only and uses the canonical `ProtectionInstrumentCommissioning.validate_binding` contract. It does not change persisted evidence, commissioning eligibility, channel configuration, unit conversion, protection calculations, validation authority, Application commands or lifecycle state. Static fetch-back only; no tests/imports/compilation/lint/CI/workflows/startup/runtime/GUI/numerical checks. Visual acceptance remains open.

## SH11-PROTECTION-SRC-13 — Commissioning revision traceability (2026-12-25)

**Status:** SOURCE UPDATED; STATIC FETCH-BACK PENDING; VISUAL ACCEPTANCE OPEN.

The selected binding evidence detail now exposes the retained commissioning record identity and commissioning revision. It inspects an optional instrument_commissioning_history sequence only when that field is already present in persisted metadata, labels entries historical/read-only, and rejects malformed history containers or entries as INVALID. It does not manufacture or append history.

The current binding contract stores a single instrument_commissioning record. Where no history field exists, the UI explicitly reports NOT RETAINED and does not claim prior revisions can be reconstructed. The current active-project configuration comparison is intentionally limited to fields actually exposed by Application read models: instrument family, RelayInput-to-channel association, channel source, signal family and available phase. Missing or changed values are shown as drift/unresolved. Full live MeasurementChannel qualification remains UNRESOLVED because the configuration read model does not expose the complete authoritative channel contract, including polarity.

**Correction to SRC-12 wording:** this is a bounded configuration-drift comparison, not full live commissioning qualification. The earlier synthesized channel adapter and claim of canonical polarity validation have been removed. Structural validity of the persisted record remains a separate status from current configuration consistency.

No historical evidence is created, deleted, rewritten or inferred. No engineering state, commissioning eligibility, channel configuration, unit conversion, protection calculation, Application command or lifecycle behavior changed. CT A/A, PT/CVT V/V and schema-v1 LEGACY-UNQUALIFIED behavior remain unchanged. Static fetch-back only; no tests/imports/compilation/lint/CI/workflows/startup/runtime/GUI/numerical checks. Visual acceptance remains open.
## SH11-PROTECTION-SRC-14 — Commissioning history integrity (2026-12-25)

**Status:** SOURCE UPDATED; STATIC FETCH-BACK PENDING; VISUAL ACCEPTANCE OPEN.

Audit of the canonical Core/Application contract confirmed that durable commissioning history already exists: ProtectionMeasurementBinding.with_commissioning archives the previous immutable commissioning payload in instrument_commissioning_history, and ProtectionConfigurationService.commission_measurement_binding replaces the binding within an Application transaction with an undo snapshot.

Closed a history-integrity gap in ProtectionMeasurementBinding.with_commissioning: when a current commissioning record is being replaced, existing history must now be a list or tuple containing only mappings. Malformed containers and entries are rejected rather than coerced (for example, a string being split into character entries). Existing entries are copied as detached mappings and the previous record is appended before the new current record is stored. Historical schema payloads remain preserved without reinterpretation.

This does not create a second history authority or new persistence store. It hardens the existing binding-owned metadata contract and preserves the existing transactional replacement/undo path. No commissioning eligibility, rating/unit interpretation, channel configuration, protection execution or lifecycle semantics changed. CT A/A, PT/CVT V/V and schema-v1 LEGACY-UNQUALIFIED retention remain unchanged. Static fetch-back only; no tests/imports/compilation/lint/CI/workflows/startup/runtime/GUI/numerical checks. Visual acceptance remains open.

## SH11-PROTECTION-SRC-15 — read-only commissioning revision timeline (2026-12-25)

**Status:** SOURCE UPDATED; STATIC FETCH-BACK PENDING; VISUAL ACCEPTANCE OPEN.

Extended the selected-binding Protection Inspector evidence summary from a history count to a chronological, read-only timeline of each persisted `instrument_commissioning_history` snapshot. Each entry identifies its sequence position, commissioning record identity, recorded revision, schema, instrument/binding/channel identities, instrument family and the stored primary/secondary rating-unit fields as recorded. Every entry is explicitly labelled `HISTORICAL SNAPSHOT — not current qualification`.

Schema-v1 entries remain `LEGACY-UNQUALIFIED` with unknown unit basis. Schema-v2 entries are restored through the Core `ProtectionInstrumentCommissioning.from_dict` contract for structural acceptance; malformed or unsupported entries are shown as INVALID with an exception category, not treated as current evidence. Non-mapping entries and malformed history containers are reported without rewriting persisted values. Timeline is shown even when the current commissioning record is missing or malformed, provided binding metadata itself is readable.

No synthetic revision numbers, timestamps, actors, or missing history are invented. No history store, qualification decision, persistence mutation, protection execution, or engineering-unit behavior added. CT A/A, PT/CVT V/V and schema-v1 retention policy unchanged. Static fetch-back only; no tests/imports/compilation/lint/CI/workflows/startup/runtime/GUI/numerical checks. Visual acceptance remains open.

## SH11-PROTECTION-SRC-16 — commissioning revision comparison (2026-12-25)

**Status:** SOURCE UPDATED; STATIC FETCH-BACK PENDING; VISUAL ACCEPTANCE OPEN.

Extended the selected-binding Protection Inspector timeline with adjacent-snapshot comparisons, including the current persisted commissioning record when it is a mapping. Comparisons use exact persisted values only, in retained chronological order, and cover schema version, instrument family and identity, binding/channel identity, primary and secondary ratings and units, ratio, polarity, phase/sequence, terminal identity/role and recorded commissioning revision. Changed fields show prior and next stored values; unchanged compared fields are explicitly reported. No unit conversion, normalization, inferred event ordering, qualification decision or historical validity is inferred from a delta.

Historical snapshots remain explicitly historical and not current qualification. Schema-v1 remains LEGACY-UNQUALIFIED with unknown unit basis. A malformed history container remains INVALID; non-mapping entries are reported and skipped for comparison without mutation. Missing current record is not synthesized. Comparison is unavailable when fewer than two mapping snapshots exist. No timestamps, actors, or revision identifiers are invented. CT A/A, PT/CVT V/V, persistence, commissioning and protection execution semantics unchanged. Static fetch-back only; no tests/imports/compilation/lint/CI/workflows/startup/runtime/GUI/numerical checks. Visual acceptance remains open.

## SH11-PROTECTION-SRC-17 — commissioning history integrity and continuity diagnostics (2026-12-25)

**Status:** SOURCE UPDATED; STATIC FETCH-BACK PENDING; VISUAL ACCEPTANCE OPEN.

Added read-only diagnostics over retained commissioning snapshots plus the current persisted record when present. Duplicate non-empty commissioning record identities and duplicate non-empty recorded revision identifiers are reported with the snapshot labels where they occur. Missing identity/revision fields are explicitly called unavailable rather than synthesized. Instrument, binding and channel lineage are assessed independently: differing persisted identities are reported as LINEAGE CHANGE, while missing fields limit continuity assessment. These are descriptive persisted-history findings only, not proof of invalid commissioning, current configuration drift, or protection eligibility. No record is repaired, reordered, rewritten, or qualified; schema-v1 remains LEGACY-UNQUALIFIED and existing malformed-entry/container handling is preserved. Static fetch-back only; no tests/imports/compilation/lint/CI/workflows/startup/runtime/GUI/numerical checks. Visual acceptance remains open.

## SH11-PROTECTION-SRC-18 — grouped commissioning Inspector records (2026-12-25)

**Status:** SOURCE UPDATED; STATIC FETCH-BACK PENDING; VISUAL ACCEPTANCE OPEN.

Reformatted the read-only commissioning timeline into distinct per-record sections: integrity/schema status; identity (record, revision, instrument, family, binding, channel); ratings and stored units (primary, secondary, ratio); polarity and phase/sequence; and terminal identity/role. Historical records remain explicitly marked historical and not current qualification. The current persisted record is now shown as a separate current snapshot with structural status only; missing and malformed current records receive explicit status lines. Duplicate identifiers, lineage continuity findings and exact adjacent persisted-field comparisons are retained. No conversion, qualification inference, history mutation or synthetic provenance is introduced. Schema-v1 remains LEGACY-UNQUALIFIED. Static fetch-back only; no tests/imports/compilation/lint/CI/workflows/startup/runtime/GUI/numerical checks. Visual acceptance remains open.

## SH11-PROTECTION-SRC-19 — explicit evidence-state separation (2026-12-25)

**Status:** SOURCE UPDATED; STATIC FETCH-BACK PENDING; VISUAL ACCEPTANCE OPEN.

Protection binding Inspector now labels four distinct evidence dimensions: historical commissioning snapshots (retained history; not current qualification); current persisted commissioning record (including NOT COMMISSIONED, LEGACY-UNQUALIFIED, INVALID or schema-v2 structurally valid); current live configuration consistency (only the fields exposed by active project read models); and full live CT/PT/CVT qualification (explicitly UNRESOLVED). Structural acceptance is explicitly scoped to stored fields, never proof of live installation qualification. Live consistency diagnostics retain the limitation that the complete authoritative MeasurementChannel contract, including polarity, is not exposed. Legacy-v1 is not used to claim live qualification; malformed or absent current records are explicitly marked NOT ASSESSED for live consistency. No evidence mutation, unit inference, qualification decision, or protection execution semantics changed. Static fetch-back only; no tests/imports/compilation/lint/CI/workflows/startup/runtime/GUI/numerical checks. Visual acceptance remains open.

### SRC-20 — Application-exposed MeasurementChannel configuration correlation
- Reconciled the Protection Inspector against the existing immutable `MeasurementChannelConfigurationReadModel` and `MeasurementChannelReadService.configuration()` contract on the #1696 workbench baseline. The DTO already exposes channel identity, source equipment identity, source-terminal reference, signal type, phase/sequence, canonical unit, nominal value, scale, polarity, timestamp domain, stale-age limit and producer identity.
- Expanded the read-only live commissioning comparison to check the persisted schema-v2 record against the active instrument family; channel/source/terminal identity; configured RelayInput association; signal family; phase/sequence; canonical secondary unit; and channel polarity checked against the explicit commissioning direction (P1_TO_P2/H1_TO_H2 → +1; P2_TO_P1/H2_TO_H1 → −1).
- The Inspector now accurately acknowledges that polarity and terminal metadata are exposed by the Application read model. It does not claim that these fields are absent.
- `EXPOSED CONFIGURATION CONSISTENT` is explicitly a detached-read-model comparison, not a Core qualification decision. Full live qualification remains UNRESOLVED because this UI path consumes the immutable DTO, not the authoritative Core `MeasurementChannel` instance supplied to `ProtectionInstrumentCommissioning.validate_binding`; no adapter or synthetic channel object is constructed.
- Schema-v1 remains `LEGACY-UNQUALIFIED`; no unit basis is inferred. No commissioning evidence, channel configuration, engineering calculation, eligibility, Application command or persistence semantics changed.
- Static source fetch-back only. No tests, imports, compilation, lint, CI/workflows, startup, runtime, GUI or numerical checks. Visual acceptance remains open.


## SH11-PROTECTION-SRC-20 — correlate exposed MeasurementChannel contract (2026-12-25)

**Status:** SOURCE UPDATED; STATIC FETCH-BACK CONFIRMED; VISUAL ACCEPTANCE OPEN.

Reconciled canonical #1696 Application read-side contract before changing the Inspector. `MeasurementChannelConfigurationReadModel` already exposes channel identity, source identity/family, canonical source-terminal mapping, signal type, phase, unit, nominal value, scale, polarity, timestamp domain, stale-age and producer identity. `MeasurementChannelReadService.configuration()` projects these directly from the authoritative Core `MeasurementChannel`; no new Core model, parallel authority, or Application read API was required.

Extended the Protection commissioning live-correlation diagnostic to compare the active RelayInput/channel association; physical source identity/family; signal family; phase; channel unit against the persisted commissioning secondary unit; and canonical channel source-terminal equipment identity/family/role against the current instrument and persisted commissioning terminal role. It also displays the current channel polarity multiplier, persisted commissioning polarity convention, nominal value, scale and unit. The numeric channel polarity multiplier is deliberately not equated to the instrument polarity convention: a validated semantic crosswalk is not established by this read-model comparison. Even when all exposed comparisons agree, full live qualification remains explicitly UNRESOLVED. Missing/ambiguous fields remain drift/unresolved rather than synthesized.

No Core/Application read model changes, no duplicate authority, no evidence mutation, no unit inference, no commissioning qualification/eligibility change, and no protection execution change. Canonical #1696 read-model and read-service source were fetched and confirmed to already expose the required fields. Static fetch-back only; no tests/imports/compilation/lint/CI/workflows/startup/runtime/GUI/numerical checks. Visual acceptance remains open.

### SRC-21 — Application-owned authoritative commissioning qualification projection
- Reused the existing #1696 Application-owned `MeasurementChannelReadService` qualification provider and `Application._measurement_channel_commissioning_qualification()`; no duplicate validator, new Core authority or alternate persistence path was introduced.
- The Application provider resolves the active project/activation scope, persisted Protection measurement bindings, and the authoritative Core MeasurementChannel from the Application-owned measurement service. It delegates stored-record/channel agreement to `ProtectionInstrumentCommissioning.validate_binding(binding, channel)`.
- The Protection Measurement Binding Inspector now reads `Application.read_measurement_channels()` alongside the detached configuration read models and indexes the immutable channel snapshots by channel identity. For structurally valid schema-v2 records, the Inspector displays the Application-projected status and its structured Core diagnostics rather than reimplementing live channel qualification in UI code.
- Removed the UI-side `_commissioning_live_diagnostics` comparison helper. The Inspector continues to use the canonical Core commissioning record parser for stored-record structural acceptance; it does not own the live qualification decision.
- Projection status is explicitly labelled channel-scoped and aggregate across persisted bindings sharing that MeasurementChannel. It is not represented as a selected-binding verdict when multiple bindings share one channel.
- Status handling is explicit: `QUALIFIED`, `INVALID`, `LEGACY-UNQUALIFIED`, `NOT COMMISSIONED`, and `NOT_REQUIRED`. Schema-v1 remains `LEGACY-UNQUALIFIED`; no rating-unit basis is inferred.
- No commissioning eligibility, binding, engineering calculation, Application command, persistence or protection execution semantics changed. The UI only renders the existing Application projection.
- Static source fetch-back only. No tests, imports, compilation, lint, CI/workflows, startup, runtime, GUI or numerical checks. Visual acceptance remains open.


### Canonical synchronization check — 2026-12-25 (SRC-21)
- Refreshed Subhendu canonical `main` at `6e57b035f3a593304cdaa8afeb2c2190fc2ff94f` and authoritative #1696 at `1f9f1f922e08bb10728c3a147a92701a2138a0d3`.
- Canonical `main` and #1696 remain diverged: main is 7 commits ahead and 3,806 commits behind #1696. Main-only additions include SH-11 FBD Core contract foundation and SH-12 runtime ownership corrections; these are separate scopes and were not wholesale merged or cherry-picked into this Protection contribution.
- SRC-21 reuses the Application qualification provider already present in #1696. No duplicate Application provider or validator was added.


### SRC-22 — Binding-specific authoritative commissioning qualification
- Added immutable Application read model `MeasurementChannelBindingCommissioningReadModel` with explicit channel identity, persisted binding identity, qualification status and Core diagnostics.
- Added `Application.read_measurement_channel_binding_commissioning(channel_id, binding_id)`. It requires an active project, resolves the requested authoritative Core MeasurementChannel from the Application-owned MeasurementChannelService, and delegates to the existing canonical commissioning provider under the Application execution lock.
- Extended the existing Application qualification provider with an optional exact binding identity filter. The existing channel-aggregate provider path remains unchanged when no binding ID is supplied; the new read API selects only the requested persisted binding and reports NOT COMMISSIONED if that exact binding is absent for the channel.
- Exact binding qualification still invokes `ProtectionInstrumentCommissioning.validate_binding(binding, channel)` against the real Core MeasurementChannel. Project activation scope is checked before and after evaluation. No synthetic channel, duplicated validator or UI-owned authority is introduced.
- Protection Inspector now consumes the binding-specific Application read model for the selected persisted binding. It displays that binding's status and diagnostics, removing the earlier channel-aggregate ambiguity from the selected-binding evidence view.
- Schema-v1 remains `LEGACY-UNQUALIFIED`; no rating-unit basis is inferred. No commissioning eligibility, engineering calculations, command routing, persistence or protection execution semantics changed.
- Static source fetch-back only. No tests, imports, compilation, lint, CI/workflows, startup, runtime, GUI or numerical checks. Visual acceptance remains open.


### SRC-23 — Selected-binding commissioning history scope integrity
- Hardened the read-only commissioning history timeline to receive the exact selected Protection measurement binding as its identity context.
- Each retained historical snapshot and the current persisted record is checked independently against the selected binding's binding ID, MeasurementChannel ID and physical instrument ID before it can participate in that binding's revision/continuity comparison.
- Missing identity fields and mismatched identities are explicitly reported as BINDING-SCOPE MISMATCH / UNRESOLVED. The retained source snapshot remains visible as evidence, but is excluded from the selected binding's revision comparison; no history is rewritten, dropped from persistence, repaired or silently reassigned.
- The selected binding's current qualification continues to use the SRC-22 Application API and canonical Core validator against the authoritative Core MeasurementChannel. A mismatched current record is therefore not presented as qualified.
- Valid matching snapshots retain the existing oldest-first exact-field comparison, duplicate record/revision diagnostics, lineage findings, schema-v1 LEGACY-UNQUALIFIED handling and structural validation. No chronology, units, identity or qualification is inferred.
- Presentation-only history scoping; no commissioning, engineering, persistence, command or protection execution semantics changed.
- Static source fetch-back only. No tests, imports, compilation, lint, CI/workflows, startup, runtime, GUI or numerical checks. Visual acceptance remains open.


### SRC-24 — Transactional commissioning-history lifecycle hardening
- Audited the canonical commissioning write path end-to-end: Core creates a detached immutable replacement via `ProtectionMeasurementBinding.with_commissioning`; the Protection configuration aggregate replaces exactly that binding; the Application transaction journal owns the inverse; CommandManager rollback and committed undo execute the inverse through the same aggregate API.
- Confirmed replacement construction, canonical commissioning/channel validation and history-shape validation all occur before aggregate mutation. A rejected record or malformed prior history therefore cannot append a partial historical snapshot.
- Hardened the narrow failure window after aggregate replacement: if registering the inverse with the active Transaction fails, the service immediately restores the exact previous immutable binding before propagating the error. A commissioning replacement can no longer remain applied without its undo/rollback entry.
- Successful recommissioning retains the prior current record in the binding-owned history before installing the new current record. Failed pre-commit execution and committed undo restore the prior binding snapshot through the registered inverse; the replacement history is therefore rolled back with the current record.
- No separate history store, UI-owned mutation, chronology synthesis, legacy qualification or unit inference introduced. Schema-v1 remains LEGACY-UNQUALIFIED. No commissioning eligibility, engineering calculations, persistence schema, command routing or protection execution semantics changed.
- Static source inspection/fetch-back only. No tests, imports, compilation, lint, CI/workflows, startup, runtime, GUI or numerical checks. Visual acceptance remains open.


### SRC-25 — Commissioning-history persistence round-trip integrity
- Traced Protection persistence end-to-end: immutable ProtectionProjectConfigurationSnapshot → ProjectPersistenceService.save() → project.json `protection` payload → ProjectPersistenceService.load() → ProtectionProjectConfiguration.from_dict() → ProtectionMeasurementBinding.from_dict(). Existing project snapshot serialization retains binding order and nested metadata values.
- Found that ProtectionMeasurementBinding previously froze only the outer metadata mapping and returned only a shallow metadata copy. Nested commissioning-history dictionaries/lists could therefore remain aliased and mutable before snapshot creation.
- Added recursive metadata freeze/thaw helpers at the canonical binding boundary. Construction and deserialization now detach nested mappings and sequences; mapping nodes become read-only and sequence nodes become immutable tuples. `to_dict()` and recommissioning produce detached plain containers without rewriting evidence values.
- Validate the retained-history container and every entry as a mapping during binding construction/deserialization. Malformed persisted history now fails closed at the Protection binding boundary instead of surviving until a later Inspector read.
- Historical entry order and exact persisted fields are preserved; no sorting, schema normalization, identity reassignment, unit conversion, inferred commissioning or deletion. Schema-v1 records remain retained as LEGACY-UNQUALIFIED evidence.
- No project package schema/version change and no alternate persistence path introduced. Static source/fetch-back only; no tests/imports/compilation/lint/CI/workflows/startup/runtime/GUI/numerical checks. Save/open runtime round-trip acceptance remains unexecuted.


## SH11-VIS-02 — reference-by-reference source parity assessment (2026-12-25)

**Assessment boundary:** this is a static source inventory against the authoritative #1696 workbench branch. It does not claim rendered visual similarity, exact interaction parity, or acceptance of vendor-specific workflows. A source capability is marked PRESENT only when a concrete GridForge implementation was located. PARTIAL means a related surface exists but the reference's full workflow or presentation is not established. MISSING means no equivalent implementation was located in the inspected source set. N/A means the reference is specialist content outside the intended GridForge product scope or cannot be treated as a GridForge UI target.

| Ordinal | Reference feature | GridForge source-parity status | Evidence / remaining difference |
|---:|---|---|---|
| 1 | PLC ladder editor | PRESENT — ladder scope | ControlWorkspace, LadderInteraction, ControlCanvas, rung projection, palette, Explorer and Inspector cover ladder authoring; compare rendered layout and symbol detail separately. |
| 2 | Electrical wiring/terminal CAD | N/A — specialist CAD | Not direct evidence of GridForge Control Ladder or SLD parity. |
| 3 | Protection evaluation matrix over SLD | PARTIAL — hybrid | Protection catalogue/TCC/coordination and SLD surfaces exist; reference-specific transmission evaluation matrix is not established. |
| 4 | SLD with navigation and analytical inset | PARTIAL — hybrid | SLD Explorer/canvas and Studies result views exist; same-screen analytical inset composition is not established. |
| 5 | Feeder relay curves and callouts | PARTIAL — hybrid | TCC and coordination panels exist; exact feeder overlay, callouts and one-line composition require GUI comparison. |
| 6 | Network topology SLD | PRESENT — core workflow | SLDEditor, canvas, ToolShelf, Explorer and Properties Inspector provide the corresponding authoring surfaces. |
| 7 | Transient stability setup and phasor analysis | PARTIAL | Study Case transient authoring and transient result view exist; equivalent phasor-analysis panel is not established. |
| 8 | SLD with toolbars and symbol rails | PRESENT — core workflow | SLDEditor header, ToolShelf and canvas are present; detailed icon/ribbon parity remains open. |
| 9 | Electrical installation schedules/design graph | N/A — specialist design | No direct GridForge scope equivalence inferred. |
| 10 | Project Merge & Sync Wizard | MISSING — dedicated workflow | Project lifecycle and import-related surfaces do not establish element-by-element Add/Modify/Delete merge reconciliation UI. |
| 11 | Function-block Logic Designer | PARTIAL — canonical contribution in progress | Root PR #2019 adds a separate FBD document/editor and typed connections; integration against #1696 and direct-manipulation visual acceptance remain open. |
| 12 | Motor protection evaluation and curve | PARTIAL | Protection settings and TCC exist; motor-specific evaluation matrix and full reference plot composition are not established. |
| 13 | SLD with measurements and command ribbon | PARTIAL | SLD annotations and editor header exist; vendor-style ribbon and exact measurement-callout behavior require comparison. |
| 14 | PLC variables, code and block editor | PARTIAL — major gap | Control Inspector/palette and Ladder are present; PLC variables table and textual code/function-block editor are not established. |
| 15 | Protection Logic statement editor | PARTIAL — major gap | Protection workspace has relay/function configuration and a protection graphics surface; equivalent statement/expression editor and element lookup are not established. |
| 16 | Transformer protection evaluation | PARTIAL | Protection TCC supports eligible ANSI 51/51N curves and coordination evidence; transformer-specific evaluation matrix is not established. |
| 17 | Relay coordination with device manager and SLD | PARTIAL | Relay Explorer, Inspector, TCC and coordination Study results exist; exact integrated device-manager/one-line layout remains unverified. |
| 18 | Dark SLD editor and symbol rail | PRESENT — core workflow | SLD editor, ToolShelf and canvas exist; theme and pixel-level match need rendered comparison. |
| 19 | Breaker properties and ANSI settings over SLD | PARTIAL | SLD Inspector and Protection function settings exist; exact breaker-dialog context and cross-workspace composition need comparison. |
| 20 | Short-circuit fault diagram and annotations | PARTIAL | Short-Circuit Study authoring/results and SLD projections exist; vendor-specific fault-bus annotation diagram is not established. |
| 21 | Project administration and lifecycle actions | PARTIAL | Project identity/lifecycle is integrated in the workbench; a dedicated projects table with archive/activate/deactivate administration is not established. |
| 22 | Transient stability network/control-block workspace | PARTIAL | Transient Study and result evidence exist; dedicated control-block authoring and vendor-specific network/control windows are not established. |
| 23 | Transient stability network with generator plots | PARTIAL | Transient signal plotting and playback exist; the exact network-plus-generator-power/impedance composition is not established. |
| 24 | 3D electrical cabinet/panel design | MISSING — specialist surface | No direct 3D cabinet/panel authoring workbench was located in the inspected SLD/workspace sources. |
| 25 | SLD, breaker properties and coordination curves | PARTIAL | SLD and Protection Inspector/TCC exist; same-view composition and full curve families require comparison. |
| 26 | Annotated electrical network diagram without application shell | PRESENT — semantic content only | SLD semantic canvas can represent network content; no UI-shell or annotation parity can be inferred from this content-only reference. |
| 27 | Multi-panel analytical dashboard and PV/transient plots | PARTIAL | Study result dashboards, power-flow chart and transient viewer exist; PV/voltage-stability analytical panels are not established as a complete equivalent. |
| 28 | SLD with relay settings table | PARTIAL | SLD and Protection Inspector exist; integrated settings-table layout remains unverified. |
| 29 | TCC and one-line comparison | PARTIAL | TCC and SLD views exist; exact combined viewport and curve styling require GUI comparison. |
| 30 | Duplicate of ordinal 29 | DUPLICATE | Same image payload as 29; no additional unique feature coverage. |
| 31 | Transient signal/event and polar analysis | PARTIAL | Transient viewer provides time-series, events, playback and quality evidence; polar-plot equivalent not established. |
| 32 | SLD combined with 3D cabinet | PARTIAL / MISSING 3D | SLD drawing exists; specialist 3D cabinet/panel view is missing. |
| 33 | Ladder editor with project navigation | PRESENT — ladder scope | Control Explorer, Ladder canvas and Inspector provide the core workflow; visual comparison remains open. |
| 34 | Feeder/equipment SLD and property grid | PRESENT — core workflow | SLD canvas and scrollable PropertiesPanel source provide the matching functional surfaces. |
| 35 | Protection relay settings and TCC | PARTIAL | Protection Inspector and TCC exist; curve-family, relay manager and exact layout parity remain open. |
| 36 | Duplicate of ordinal 35 | DUPLICATE | Same image payload as 35; no additional unique feature coverage. |
| 37 | AutoCAD Electrical schematic editor | N/A — specialist CAD | Not direct evidence of GridForge SLD or Ladder parity. |
| 38 | SEL Protection Logic editor | PARTIAL — major gap | Protection relay/function authoring exists; dedicated text/expression logic editor and element lookup are not established. |
| 39 | User/role administration | MISSING — dedicated workflow | No corresponding user manager/role-permission matrix UI was located in the inspected workbench surfaces. |
| 40 | 3D electrical cabinet/panel environment | MISSING — specialist surface | No direct 3D cabinet/panel authoring workbench was located. |
| 41 | Network SLD with Protection evaluation | PARTIAL | SLD and Protection result panels exist; same-screen evaluation table is not established. |
| 42 | Feeder relay coordination assistant | PARTIAL | Coordination grading, CTI/timing evidence and TCC exist; vendor-specific assistant workflow remains unverified. |
| 43 | Multi-device TCC coordination plot | PARTIAL | TCC panel renders eligible 51/51N curves; generic multi-device curve comparison is not established as equivalent. |
| 44 | PLC function-block diagram | PARTIAL — canonical contribution in progress | Root PR #2019 adds FBD canvas and typed wiring authoring; #1696 reconciliation and rendered acceptance remain open. |
| 45 | Transient time-step variable selector and speed trace | PARTIAL | Transient signal selector, time-series chart and playback exist; reference-specific variable table/trace composition remains unverified. |
| 46 | Equipment SLD with property grid | PRESENT — core workflow | SLD canvas and PropertiesPanel are present; exact visual hierarchy and field coverage need GUI comparison. |
| 47 | TCC with feeder one-line and relay curves | PARTIAL | TCC and SLD capabilities exist; exact integrated curve/one-line view remains unverified. |
| 48 | Feeder SLD, TCC and sequence-of-operation report | PARTIAL | SLD, Protection coordination and report documents exist; a combined sequence-of-operation page matching the reference is not established. |
| 49 | PLC FBD canvas with block catalogue and I/O | PARTIAL — canonical contribution in progress | Root PR #2019 adds function-block types, port definitions and typed connections; direct canvas manipulation and #1696 integration remain open. |
| 50 | Electrical control/wiring schematic CAD | N/A — specialist CAD | Not direct evidence of GridForge Ladder or Protection TCC parity. |
| 51 | Short-circuit device-duty network diagram | PARTIAL | Short-Circuit Study and contribution/equipment result tables exist; exact device-duty diagram and annotations are not established. |
| 52 | Duplicate of ordinal 51 | DUPLICATE | Same image payload as 51; no additional unique feature coverage. |
| 53 | Compact SLD and equipment properties | PRESENT — functional surface | SLD and Properties Inspector exist; compact/responsive behavior and exact density remain unverified. |
| 54 | PLC/automation FBD logic | PARTIAL — canonical contribution in progress | Root PR #2019 supplies a separate FBD authoring surface; visual parity and workbench integration are pending. |
| 55 | Compact SLD and equipment properties | PRESENT — functional surface | SLD and Properties Inspector exist; responsive/compact visual acceptance remains open. |
| 56 | IEC 909 Short Circuit Report | PARTIAL — report content | Study result export and immutable Studies report documents exist; an IEC 909 formatted report template/page layout is not established. |
| 57 | Automation FBD with grouped fault logic and HMI navigation | PARTIAL — canonical contribution in progress | Root PR #2019 adds FBD pages/nodes/typed wiring; grouped automation logic and HMI navigation are still not established. |

### Cross-family source findings

| Area | Confirmed source capability | Explicit gap / acceptance boundary |
|---|---|---|
| SLD | `SLDEditor` has Tool Shelf, Explorer, Canvas, Inspector, Messages, Tool Settings, Overlay, document tabs, splitters, region visibility and user presentation preferences. | Exact visual proportions, toolbar density, ribbon equivalence, compact layouts and full reference-field comparison require rendered GUI evidence. |
| Control | `ControlWorkspace` is a first-class Ladder workspace with canvas, palette, Explorer, Inspector, execution feedback and project-scoped Application commands. Inspector includes capability-driven editors, action bindings, interlocks and engineering signal bindings. | Dedicated PLC/FBD canvas, variables table, textual code editor, grouped automation and HMI workflows remain unproven/partial. Do not call FBD parity complete. |
| Protection | Relay Explorer, function authoring, settings Inspector, ANSI catalogue, TCC panel and Study-derived coordination grading/plot are present. #2018 adds selected-binding commissioning evidence/history and scope diagnostics on the Madhuri contribution branch. | TCC renderer is specifically described for eligible ANSI 51/51N curves; do not imply every ANSI function has a TCC. Exact vendor layouts and broader relay evaluation matrix remain open. |
| Studies | Study Case authoring supports Power Flow, Short-Circuit, Transient Stability, Contingency and Protection Study; phase-domain fault legs and Protection coordination pairs are authored explicitly. Study Inspector exposes lifecycle, freshness, validation, convergence, result, provenance and diagnostics. | Phasor/polar/PV and vendor-specific multi-panel study layouts are not established by the inspected source. |
| Transient results | Signal selector, time-series chart, bounded playback, event timeline, discontinuity and pre/post boundary evidence, solver quality and provenance are present. | Vendor-specific network/control-block composition and exact plot styling remain open. |
| Reports | Application builders exist for SLD, Control, Protection and Studies immutable report documents. Reports workspace has Engineering Reports catalogue, SLD/Study generation actions, report export and four-discipline package action. | Exact IEC 909 report layout and any vendor-specific PDF/page styling are not established by this source review. |
| Libraries | Library workspace has search, Equipment Library, Model Library, Simulation Providers and Project Equipment tabs, tables/details, model/equipment activation and project-scoped engineering data editor. | Exact vendor catalogue hierarchy, editing coverage and visual density require comparison. |
| Project / diagnostics | MainWindow provides engineering navigation and project/revision/save-state chrome; Messages panel supports search, severity/stream/source filters and diagnostic navigation. | Dedicated Project Merge & Sync Wizard and User/Role Manager are not established in the inspected sources. |
| 3D / wiring CAD | SLD supports 2D electrical network modelling. | Dedicated 3D cabinet/panel design and specialist electrical wiring CAD are not established; treat as explicit out-of-scope or future product decision, not hidden parity. |

### Priority gaps derived from the reference set

1. **VIS-GAP-01 — Control function-block authoring:** dedicated FBD canvas, block palette, typed ports/wiring, grouped automation logic and project/HMI navigation. Existing Ladder implementation is not a substitute.
2. **VIS-GAP-02 — Control PLC engineering panes:** variables/symbol table and textual/code-oriented editor where product scope requires them.
3. **VIS-GAP-03 — Protection logic authoring:** statement/expression editor and element lookup, distinct from relay settings Inspector.
4. **VIS-GAP-04 — Protection combined views:** feeder/SLD + relay settings + TCC composition and sequence-of-operation evidence presentation.
5. **VIS-GAP-05 — Study analytical result families:** phasor/polar/PV/voltage-stability and short-circuit device-duty diagram projections where supported by canonical result read models.
6. **VIS-GAP-06 — Project administration:** explicit merge/reconciliation workflow and role administration require product-scope decisions before implementation.
7. **VIS-GAP-07 — Report presentation:** IEC 909-style short-circuit report layout and report-page formatting; retain Application report-document authority.
8. **VIS-GAP-08 — Rendered acceptance:** all 54 unique images still need per-screen detail comparison against actual GridForge screenshots. Source presence alone is not visual acceptance.

**Implementation guard:** do not begin new feature work solely because a vendor screenshot depicts it. First establish product scope, canonical Core/Application contracts and ownership in #1696. Specialist CAD/3D references are not authorization to create duplicate or UI-owned engineering authority.

**Verification:** static source fetch-back only. No tests, imports, compilation, lint, CI/workflows, startup, runtime, GUI or numerical checks. #1696 remains authoritative; the Madhuri branch remains 78 ahead / 0 behind the recorded #1696 baseline. PR #2018 remains Draft/open.


## VIS-GAP-01 — Control FBD contract boundary audit (2026-12-25)

**Decision: do not implement a presentation-only FBD canvas on the current #1696 contract.** The source audit does not establish a first-class semantic FBD document/model or an Application-owned FBD authoring lifecycle.

### Confirmed canonical source

- `core/control/logic/ladder.py` defines `LadderProgram`, `LadderRung` and `LadderElementRef`; its module contract explicitly describes program/rung membership while LogicEngine owns signals, dependencies, state and evaluation.
- `core/application/commands/control_commands.py` exposes immutable Control component, signal connection/disconnection, dependency and Ladder rung commands. The available layout commands are rung/element-oriented.
- `core/application/control_command_handlers.py` routes these commands to the Application-owned Control service and preserves the Application transaction boundary.
- `ui/control/control_workspace.py` constructs `ControlCanvas`, `LadderInteraction`, `ControlToolPalette`, `ControlExplorer` and `ControlInspector`; the view is explicitly named `ControlLadderView`.
- `ui/control/ladder/ladder_projection.py` projects the immutable `ControlProgramReadModel` to the existing ControlCanvas. `ladder_geometry.py` encodes rung rows and component positions.
- `ControlInspector` supports capability-driven configuration, action bindings, interlocks and engineering signal mappings. These are valuable reusable contracts, but they do not establish FBD document layout, block grouping, typed pin geometry or FBD-specific execution semantics.

### Contract gap — required before UI implementation

1. No dedicated Core FBD program/document, network, node, group or layout contract was located.
2. No explicit FBD read model or Application command family for create/move/group/ungroup/connect/disconnect FBD nodes was located.
3. No canonical typed-pin contract covering FBD input/output direction, data type, cardinality, fan-out and compatibility was established by the inspected Ladder surface.
4. No FBD-specific persistence, revision, undo/redo, copy/paste or migration contract was established.
5. Existing generic LogicEngine components/connections must not be assumed to imply a complete graphical FBD authoring model.

### Required ownership-correct next design step

- Define the FBD semantic contract in Core only after auditing existing LogicEngine component/port/dependency types and deciding whether they can safely represent a graph without Ladder rung membership.
- Define Application-owned immutable commands, transactions, read models, persistence and revision semantics for graph authoring; preserve the current Control Application boundary.
- Keep FBD geometry, block grouping, routing, selection and rendering in UI presentation adapters. Do not place execution semantics, graph authority or persisted layout truth solely in Qt widgets.
- Reuse canonical Control component identities and signal semantics where valid; do not create duplicate component, signal, execution or project identity authorities.
- Only then implement a dedicated FBD editor as a separate Control view alongside Ladder, not as a replacement for the existing Ladder workspace.

**No code change made for VIS-GAP-01:** the required semantic/Application contract is not established, so a UI-only implementation would create disposable graphics with no canonical lifecycle and violate the frozen architecture. This is an intentional stop condition, not a completed feature.

Verification: static source inspection/fetch-back only. No tests, imports, compilation, lint, CI/workflows, startup, runtime, GUI or numerical checks.


## VIS-GAP-01B — Canonical FBD contribution discovery and #1696 reconciliation audit

**Canonical contribution discovered:** Subhendu PR [#2019](https://github.com/SubhenduMishra29/GridForge/pull/2019), branch `sh11/fbd-core-contracts`, head `e55872b619f52075bcacd09d6504b7cfefd594f5`. This contribution already implements a substantial FBD tranche. Do not create a duplicate FBD model/editor in Madhuri while this contribution is active.

### Corrected LogicEngine/FBD assessment

The earlier VIS-GAP-01 boundary statement is refined:

- Existing Core `LogicEngine` already owns registered component records, immutable incarnation UUIDs, directed signal connections, explicit execution dependencies, connection-derived dependencies, deterministic topological evaluation and cycle rejection.
- `ControlSignal` provides direction-specific input/output definitions, requiredness, descriptive unit/description and scalar `bool/int/float` types. `LogicEngine._validate_connection_endpoints` checks source-output and target-input direction, endpoint identity, signal names and type compatibility.
- Boolean-to-numeric implicit conversion is prohibited. Integer/float connections are accepted as numeric-compatible; bool is only compatible with bool. One upstream driver is permitted per target input; outputs may fan out.
- A signal connection is not the same as an explicit execution dependency. The engine derives ordering dependencies from active signal edges and retains explicit dependencies independently.
- Ladder is a separate program/rung placement representation over the same LogicEngine; it is not the graph execution engine itself.
- Therefore FBD should reuse the existing LogicEngine for execution, not add another evaluator or component registry. FBD's separate authoring document/page/node/typed-variable model is the missing representation/lifecycle layer.

### What root PR #2019 already contributes

- Headless `FBDDocument`, `FBDPage`, `FBDNode`, `FBDConnection`, `FBDVariable` contracts with schema-v1 serialization, typed variables, scoped ownership, immutable recursive JSON metadata/parameters, and same-page typed wire validation.
- Optional FBD persistence in `ControlConfiguration`, project save/load through the existing Control payload, and a detached FBD read projection.
- Application-owned atomic document/page/node/connection/variable commands and transaction undo through the existing Control CommandManager.
- Canonical component port definition API, FBD canvas projection, Variables pane, and a separate FBD tab beside Ladder.
- Runtime compilation into the existing LadderProgram-owned LogicEngine; generated runtime components/connections are not persisted as Ladder components.
- Stale definition/port snapshots are diagnosed and explicit RETAIN-bound execution is disabled until retained-value persistence exists.

### #1696 integration blockers — file-by-file, no wholesale merge

PR #2019 targets `main`, not the #1696 workbench branch. Its head compares **117 ahead / 3,806 behind #1696** and GitHub currently reports it non-mergeable. It must not be merged wholesale or used as the Madhuri branch base.

1. **ControlConfiguration schema/fields:** #1696 has schema-v2 Control configuration and `feedback_bindings`; the root FBD branch version inspected defaults to schema version 1 and does not expose the #1696 feedback_bindings field. Reconcile onto the current #1696 aggregate while preserving schema-v2 and feedback bindings; keep FBD document schema versioning distinct from the enclosing Control schema.
2. **Clone/fork behavior:** #1696 already owns `clone_for_project` and `fork_for_project` with explicit component-incarnation identity policy. These methods are absent from the root FBD branch's ControlConfiguration version. They must be preserved and extended, not replaced.
3. **FBD clone/fork identity policy:** a project clone should preserve FBD document/page/node/variable identities and all references while detaching nested containers. An independent fork must regenerate FBD document/page/node/variable identities consistently and remap page/local `scope_owner_id`, connection endpoints, input/output variable bindings and any FBD-owned references. Deterministic runtime component IDs must then derive from the fork's new document/node IDs. Do not silently copy old identity-bound FBD state into a fork.
4. **Application merge:** preserve #1696 Control command/read-model/service contracts, measurement/control feedback paths, event and transaction ownership, and the active project/revision lifecycle. Reconcile each touched Application file against #1696 rather than replacing it with main-based source.
5. **Runtime lifecycle:** verify that candidate FBD compilation/replacement and transaction rollback preserve the previous active runtime exactly on rejection; failed graph compilation must not leave a partially registered FBD runtime. Keep Ladder execution independent when FBD execution is disabled.
6. **Persistence lifecycle:** FBD document serialization is present, but runtime component state and RETAIN values are not persisted across save/reopen. Archive/restore, project clone/fork, schema migration and provenance must be integrated before claiming lifecycle completion.
7. **Authoring acceptance:** current FBD canvas is a passive projection and the workspace uses selector/button/property forms for node and connection authoring. It is not yet proven equivalent to direct-manipulation graphical block placement/wiring in the reference images. Rendered GUI acceptance remains open.

### Current disposition

- Root PR #2019 is a substantive canonical contribution, not a missing feature to duplicate.
- Keep Madhuri PR #2018 focused on Protection; do not mix FBD code into its branch.
- The next FBD work should be a selective #1696 reconciliation plan and preservation of the #1696 schema-v2/feedback/clone/fork contracts. Wait for canonical PR #2019 to be rebased/reconciled against #1696 or for an explicitly scoped file-level integration request before creating duplicate implementation.
- SH-11 FBD source coverage is now **PARTIAL / CONTRIBUTION IN PROGRESS**, not MISSING. Direct-manipulation and lifecycle acceptance remain open.

Verification: GitHub source/PR metadata inspection only. No tests, imports, compilation, lint, CI/workflows, startup, runtime, GUI or numerical checks.
