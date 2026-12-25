# SH-11 — 57-image reference-to-screen family matrix

**Status:** preliminary visual-family inventory; not a screen-by-screen product comparison.

## Archive identity and handling

- Source: Library file `57-images.zip`.
- Archive entries: 57.
- Unique image payloads: 54 (SHA-256 deduplication).
- Duplicate pairs by archive ordinal: 29/30, 35/36, 51/52.
- Review method: five contact sheets, with all 54 unique images visually inspected at contact-sheet scale.
- Archive filenames are opaque generated names; ordinal numbers below refer to the archive's stable sorted extraction order for this review, not original `chart-N` names.
- Contact-sheet scale is sufficient to classify broad screen families, but not to verify small labels, detailed control states, typography, or exact interaction behavior.

## Reference families (cross-cutting index; individual dispositions are authoritative below)

| Family | Archive ordinals (overlap is intentional) | Visual evidence represented | GridForge source surface to compare | Current source inventory | Status |
|---|---|---|---|---|---|
| Power-system SLD / network modelling | 4, 6, 8, 13, 18, 19, 22, 25, 26, 28, 29, 30, 34, 42, 46, 48, 51, 52, 53, 55 | One-line/network diagrams, buses/feeders, project hierarchy, equipment properties, protection/study overlays | `ui/editors/sld/sld_editor.py`, `ui/canvas/graphics_view.py`, `ui/editors/common/tool_shelf.py`, `ui/panels/default_panels.py`, `ui/main_window.py` | Four-region SLD editor, canonical ToolShelf, Explorer, Inspector, annotation and diagnostics paths are source-backed; hybrid screens remain split by discipline ownership | 57-ENTRY SOURCE MATRIX COMPLETE; GUI ACCEPTANCE OPEN |
| Protection settings / logic / TCC / coordination | 3, 5, 12, 15, 16, 17, 19, 25, 28, 29, 30, 35, 36, 38, 42, 43, 47, 48, 54 | Relay settings, fault/evaluation matrices, ANSI/SCL logic, grading curves and coordination results | `ui/protection/protection_workspace.py`, `ui/protection/protection_engineering_panels.py` | Protection workspace, Function Catalogue, settings authoring, TCC and Coordination panels are source-backed; specialist logic editor and some integrated layouts remain partial | SOURCE COMPARED; VISUAL ACCEPTANCE OPEN |
| Control / ladder / function-block / automation | 1, 11, 14, 22, 33, 41, 44, 49, 57 | Ladder rungs, control schematics, function blocks, signal links, program variables and automation navigation | `ui/control/control_workspace.py`, `ui/control/control_toolbar.py`, `ui/canvas/control_canvas.py`, `ui/control/ladder/` | Ladder source is present; dedicated FBD, variable/code panes and HMI navigation are not established in the reviewed source | SOURCE COMPARED; FBD PARITY OPEN |
| Studies / transient / analytical plots | 3, 7, 20, 22, 23, 27, 31, 45, 51, 52, 56 | Study configuration, short-circuit fault views, transient signal/result plots, multi-analysis dashboards and report artifacts | `ui/workspace/engineering_workspace_tabs.py`, `ui/panels/transient_result_view.py`, `ui/panels/study_cases_panel.py`, report document/export | Study authoring, result catalogues, transient playback/inspection and report export are source-backed; polar plot and full multi-analysis dashboard parity remain partial | SOURCE COMPARED; VISUAL ACCEPTANCE OPEN |
| Electrical CAD, project administration, library and panel design | 2, 9, 10, 21, 24, 32, 37, 39, 40, 41, 50, 55 | Multi-page wiring CAD, installation schedules, merge wizard, project/user administration, 3D cabinet design and IED mapping | `ui/editors/library/library_workspace_view.py`, `ui/panels/default_panels.py`, `ui/workspace/document_manager.py`, SLD/Control editors | Library, project lifecycle, SLD and instrumentation surfaces cover adjacent capabilities; general E-CAD, merge UI, user administration, 3D cabinet and IED mapping are not established | SOURCE COMPARED; PRODUCT GAPS OPEN |


## SLD family — individual reference-to-surface mapping (source inventory, 2026-12-24)

The earlier family assignment was too broad. The following 10 archive ordinals were individually reopened at full resolution. Only ordinals 4, 6, 8, 13 and 46 are direct SLD application-screen candidates; 26 is an electrical network diagram without an application shell, 24 is a 3D cabinet/panel design with embedded electrical drawings, and 38/44/49 belong to specialist Protection/Control logic editors. Ordinals are the stable sorted extraction order documented above, not chart-N filenames.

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

### Explicit exclusions and reassignment from the former SLD family row

- 2, 37, 40, 41 and 50 are industrial electrical wiring/control-schematic CAD screens, not power-system SLD screens or PLC function-block editors. Ordinal 18 is a power-system SLD editor; ordinal 33 is a ladder-logic editor. Ordinals 11, 14, 44, 49 and 57 are Control logic/function-block references. Ordinal 52 duplicates ordinal 51 by archive SHA-256 and is counted once for unique-reference coverage.
- 10 is the Merge & Sync Wizard; 39 is User Manager; 21 is project administration; 31 is transient result analysis. Ordinal 22 is a hybrid CYME network/study/control screen with Explorer, toolbox, one-line, transient-stability block diagram and plot. Ordinal 56 is the IEC 909 Short-Circuit report artifact.
- 24 and 32 are 3D electrical cabinet/panel design references; ordinal 40 is an EPLAN multi-page wiring editor. These are related electrical design surfaces, not direct power-system SLD editor references.
- 29/30 are an exact duplicate Protection coordination + SLD reference; 35/36 are an exact duplicate Protection study/TCC reference; 51/52 are an exact duplicate Short-Circuit device-duty + SLD reference. Ordinal 38 is a Protection Logic editor and ordinal 15 is an SCL/protection logic-node editor.
- 19 is a power-system SLD with a right-side Protection settings Inspector; ordinal 25 is an integrated distribution-board, properties and TCC view. Both are hybrid SLD + Protection references, not 3D cabinet or multi-window views.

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

This completes the identified source-level token migration for these surfaces. It does not prove responsive behavior or visual equivalence. The 57-image archive is now reconciled entry-by-entry in the numbered matrix; the three exact duplicate pairs remain separately numbered and excluded only from unique-screen counts. SH-11 remains PARTIAL pending actual GridForge screenshot capture, individual reference-to-screen comparison and authorized GUI acceptance.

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

Protection and Reports source composition is already tokenized in the inspected regions; absence of another local spacing/height literal is not evidence of visual equivalence. The numbered 57-entry source matrix now records the reference components, controls, interactions and source disposition individually. Detailed rendered comparison remains blocked until a merged, authorized GUI build is available. SH-11 remains PARTIAL.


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

- Ordinal 41 is an industrial electrical control-schematic CAD screen with a symbol catalogue and virtual digitizer/component strip; it is not a Protection coordination screen or a PLC function-block editor.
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


## SH-11 — numbered 57-entry reference-to-source reconciliation (2026-12-25)

**Archive basis:** Library artifact `57-images.zip`; archive image-entry order with the directory entry excluded. All 57 ordinals are retained. Exact duplicate payload pairs are 29/30, 35/36 and 51/52, confirmed by SHA-256. The duplicate rows remain independently traceable but do not increase unique-reference coverage.

**Status vocabulary:** `SOURCE PRESENT` means the mapped GridForge capability is present in source, not visually accepted. `PARTIAL` means only part of the depicted composition/interaction is source-evidenced or the reference spans separate GridForge workspaces. `NOT PRESENT IN REVIEWED SOURCE` means no corresponding product surface was found in the inspected source tree. None of these statuses asserts runtime behavior.

| # | Intended workspace | Reference component and layout | Visible controls / intended interaction | GridForge source comparison |
|---:|---|---|---|---|
| 1 | Control — ladder | Ladder-rung canvas, project/program tree, contact/coil palette and command toolbar | Select contact/coil, place on rung, connect branches, edit program and navigate project | `ControlWorkspace`, `_LadderView`, `ControlCanvas`, LadderInteraction and Control tool palette provide a source-backed ladder authoring surface. **SOURCE PRESENT; visual acceptance deferred.** |
| 2 | Electrical CAD — wiring / terminal schematic | Multi-page electrical drawing, page navigator, symbol/device insert ribbon and property overview | Select page, insert symbols/devices, connect terminals, inspect component properties | SLD and PT/CVT physical secondary-circuit editing exist, but a general multi-sheet electrical CAD page editor and terminal-strip design surface were not found. **PARTIAL / SPECIALIST CAD GAP.** |
| 3 | Protection + SLD | Protection audit matrix over a feeder one-line, with adjacent characteristic/coordination plots | Select study case, expand fault types, inspect protected-element results and compare plot traces | Protection workspace, evaluation/TCC panels and SLD projection provide the underlying owners; the reference combines them in one screen. **PARTIAL — separate workspace composition.** |
| 4 | SLD + engineering analysis | Electrical one-line drawing with project/navigation tree and embedded analytical inset | Navigate project, select/edit network objects, inspect associated analysis | SLDEditor, ProjectPanelWidget, PropertiesPanelWidget and Study/Results views exist; embedded analytical inset composition is not established. **PARTIAL HYBRID.** |
| 5 | Protection coordination + SLD | Feeder one-line with multiple time-current curves and device callouts | Select protective devices, compare grading curves and inspect feeder positions | ProtectionTCCPanel / ProtectionCoordinationStudyPanel and SLD canvas are source-backed; no single combined screen is evidenced. **PARTIAL HYBRID.** |
| 6 | SLD | Two network one-lines in adjacent drawing panes with equipment labels and toolbars | Navigate/compare drawings, select network equipment and inspect connections | SLDEditor, document tabs and SLD canvas are present; simultaneous side-by-side independent document composition is not established. **PARTIAL.** |
| 7 | Studies — transient stability | Study configuration, signal/event tables and phasor/plot region | Choose study mode, configure time/events, select signals and inspect phasor/result plots | StudyCasesPanelWidget and TransientResultViewWidget provide authoring, signal/event inspection and time-series results; exact phasor plot parity is not established. **PARTIAL.** |
| 8 | SLD | Dominant one-line canvas with dense top toolbar and vertical symbol/tool rail | Activate drawing tools, place equipment, connect network and navigate canvas | SLDEditor, canonical ToolShelf, GraphicsView and SLDController provide the source-owned interaction path. **SOURCE PRESENT; visual acceptance deferred.** |
| 9 | Electrical installation design | Installation project tree, electrical drawing, cable/material schedules and protection-versus-cable intersection graph | Navigate installation hierarchy, inspect schedules and open coordination/intersection analysis | LibraryWorkspaceView, Study/Reports and SLD cover adjacent catalogue/result capabilities; a dedicated electrical-installation design workspace and cable-intersection graph were not found. **PARTIAL / PRODUCT GAP.** |
| 10 | Project engineering — merge/synchronization | Merge & Sync Wizard with device-family filters and source/target comparison table | Filter AC/DC/device families, review Same/Modified/Add/Delete actions, accept/reject rows, finish or cancel | No equivalent Merge Elements / Merge & Sync UI was found in the reviewed GridForge UI tree. Project lifecycle and persistence are not substitutes for merge semantics. **NOT PRESENT IN REVIEWED SOURCE.** |
| 11 | Control — logic / function blocks | Logic Designer canvas with connected function blocks, signal lines and editing toolbar | Select blocks, connect signals, edit logic and navigate a logic network | ControlWorkspace and LadderView exist, but the inspected ControlCanvas path is ladder-oriented; dedicated FBD authoring is not established. **PARTIAL — FBD GAP.** |
| 12 | Protection — motor | Motor-protection evaluation table beside a time-current curve | Select motor/protection record, inspect trip/setting results and compare curve | Protection workspace, relay/function Inspector and TCC panel provide the corresponding source owners. **SOURCE PRESENT at capability level; visual acceptance deferred.** |
| 13 | SLD | Annotated grid-based one-line with project/system toolbar and measurement callouts | Select equipment, edit annotations, use drawing/navigation tools and inspect values | SLD projection, GraphicsView, annotation tools and PropertiesPanelWidget are source-backed. **SOURCE PRESENT; exact ribbon correspondence not claimed.** |
| 14 | Control — PLC programming | Variables table, code/function-block editor, component catalogue and project navigation | Select variables, edit code/logic, insert blocks and navigate project objects | Control Inspector/palette and LadderView exist; a variable table, code editor and FBD editor were not established in the reviewed Control source. **PARTIAL — programming-pane gap.** |
| 15 | Protection — SCL / logic-node authoring | Protection-function catalogue on the left, multi-tab logic-node schematic in the center | Select protection function, switch scheme tabs, edit/inspect logic nodes and equipment references | ProtectionFunctionCatalogPanel and ProtectionFunctionAuthoringDialog cover catalogue/settings; a graphical SCL logic-node editor is not established. **PARTIAL.** |
| 16 | Protection — transformer | Transformer protection evaluation matrix and relay coordination plot | Select transformer/relay, inspect protection stages and compare coordination curve | Protection workspace, function settings and TCC/coordination panels provide source-backed counterparts. **SOURCE PRESENT at capability level; visual acceptance deferred.** |
| 17 | Protection — feeder coordination | Device manager, relay settings table and multi-device TCC plot alongside one-line | Select device, edit relay settings, inspect curves and navigate feeder | ProtectionExplorer, Protection Inspector, function authoring and coordination/TCC panels are source-backed. **SOURCE PRESENT at capability level; combined layout unverified.** |
| 18 | SLD | Power-system one-line editor with project menu, symbol/tool rail, canvas and drawing title block | Insert/edit electrical equipment, connect buses/feeders and navigate drawing tools | SLDEditor, ToolShelf, CanvasComposition and SLDController provide the canonical SLD source path. **SOURCE PRESENT; visual acceptance deferred.** |
| 19 | SLD + Protection Inspector | One-line feeder canvas with right-side ANSI protection settings grid and selected-device callout | Select device, locate affected element, inspect/edit ANSI settings and saved values | SLD selection/Properties Inspector and Protection settings are source-backed but live in separate ownership surfaces. **PARTIAL HYBRID.** |
| 20 | Studies — Short Circuit + SLD | Faulted one-line with remote voltage/current and fault-bus annotations | Select fault location/type, inspect remote/fault values and compare network state | StudyCasesPanelWidget and Short-Circuit result/report paths are present; equivalent live fault-annotation overlay on the SLD is not established. **PARTIAL.** |
| 21 | Project administration | Project list with GUID/path, lifecycle state, timestamps and user/action columns | Search/select project; archive, activate, deactivate or inspect registration state | DocumentManager, project lifecycle and persistent project chrome exist; a project-administration grid with these lifecycle actions was not found. **PARTIAL / ADMIN UI GAP.** |
| 22 | Hybrid — SLD + Studies + Control | CYME-style Explorer and toolbox with network canvas, secondary one-line pane, transient block diagram and plot | Select network equipment/tools, inspect properties, open control block and transient result panes | GridForge has separate SLD, Control and Studies/Results source surfaces; this reference's multi-window combined composition is not established. **PARTIAL HYBRID.** |
| 23 | Studies + SLD | Network one-line with generator operating annotations and separate power/impedance plots | Select transient run/signals, inspect generator values and compare plot traces | SLD and TransientResultViewWidget are source-backed; separate generator power/impedance plot pairing is not established as this combined view. **PARTIAL.** |
| 24 | 3D electrical cabinet / panel design | 3D cabinet model with embedded electrical drawings and equipment panes | Navigate cabinet, select panel/equipment, inspect placement and associated schematic | No 3D cabinet/panel-design workspace was found. Equipment Library is not a 3D cabinet editor. **NOT PRESENT IN REVIEWED SOURCE.** |
| 25 | SLD + Protection / distribution-board design | Distribution-board tree, equipment/property form, one-line/board editor and TCC plot | Select board/device, edit ratings/settings, switch curve modes and inspect coordination | GridForge has SLD/Inspector and Protection/TCC workspaces, but not this integrated board-design composition. **PARTIAL HYBRID.** |
| 26 | SLD — electrical content reference | Annotated one-line drawing with colored operating values and highlighted network region; no application shell | Interpret network/equipment labels and operating annotations; no visible app controls | SLD semantic model/projection and annotation rendering are source-backed. Since no app chrome is shown, no shell parity is inferred. **SOURCE PRESENT for content path; visual acceptance deferred.** |
| 27 | Studies — multi-analysis dashboard | Multi-pane PV/voltage-stability plots, transient response charts, scatter plot and network overview | Select study/result, compare plot panes and inspect network context | Study/Results and transient views exist, but the complete multi-analysis dashboard and all depicted plot types are not established together. **PARTIAL.** |
| 28 | SLD + Protection Inspector | Dark one-line canvas beside relay settings/device table | Select relay/device, inspect settings and correlate selected device with feeder | SLD and Protection source owners exist separately; theme and combined arrangement are not evidence of GridForge rendering. **PARTIAL HYBRID.** |
| 29 | Protection coordination + SLD | Feeder one-line, TCC plot and device/result tables | Select feeder/device, inspect curves and compare settings/results | SLD and Protection coordination/TCC panels provide the corresponding source capabilities. **PARTIAL HYBRID; duplicate of #30.** |
| 30 | Protection coordination + SLD | Exact duplicate of #29 | Same interactions as #29; retained as a separate archive ordinal | Same source mapping as #29. **DUPLICATE OF #29; no additional unique-screen coverage.** |
| 31 | Studies — transient result analysis | Result-analysis dialog with start/end time, contingency identity, signal table and polar plot | Choose time window/contingency, sort by magnitude or rank, set top-count and inspect polar signal distribution | TransientResultViewWidget supports signal selection, time-series chart, playback, event/quality/discontinuity inspection and boundary comparison; polar chart, magnitude/rank sort and top-count controls are not established. **PARTIAL — polar-analysis gap.** |
| 32 | 3D cabinet / panel design + SLD | 3D electrical panel/cabinet view alongside one-line drawing and project tree | Navigate cabinet/project, select panel devices and correlate to drawing | No 3D cabinet design surface was found; SLD and library surfaces cover only the drawing/catalogue portions. **NOT PRESENT IN REVIEWED SOURCE for 3D panel design.** |
| 33 | Control — ladder programming | Ladder editor with contact/coil catalogue, rung canvas and operand/property editor | Select contact/coil, choose operand/type/number, edit rung branches and switch programming/simulation views | ControlWorkspace, LadderView, LadderInteraction, Control palette and scheduler/readback controls provide ladder authoring/execution surfaces. **SOURCE PRESENT for ladder; full simulation-pane visual match unverified.** |
| 34 | SLD | One-line canvas with left symbol toolbar and right engineering property grid | Place/select equipment, inspect and edit properties, navigate drawing tools | SLDEditor, ToolShelf, PropertiesPanelWidget and command-backed editing are source-backed. **SOURCE PRESENT; visual acceptance deferred.** |
| 35 | Protection — study / coordination | Protection study workspace with settings, fault/result matrix and TCC curve | Select protection study, inspect fault/device results and compare curve | Protection workspace, fault/scenario authoring, Inspector and coordination/TCC panels provide source counterparts. **SOURCE PRESENT at capability level; duplicate of #36.** |
| 36 | Protection — study / coordination | Exact duplicate of #35 | Same interactions as #35; retained as a separate archive ordinal | Same source mapping as #35. **DUPLICATE OF #35; no additional unique-screen coverage.** |
| 37 | Electrical CAD — panel schematic | Dark electrical schematic editor with project manager, drawing canvas, wire/component commands and layer tools | Navigate project drawings, place/edit wires/components, manage layers and select objects | GridForge SLD canvas supports power-network symbols/connections; a general AutoCAD Electrical page/project/layer editor was not found. **PARTIAL / CAD SCOPE GAP.** |
| 38 | Protection — logic editor | Protection function tree/list with logic statements and editing pane | Select protection function, inspect/edit logic and navigate equipment/functions | Protection catalogue and settings authoring exist; dedicated graphical/textual protection logic editor is not established. **PARTIAL.** |
| 39 | User / security administration | User Manager grid with user identity and role-permission matrix | Add user, change password, disable password, register/unregister and assign role permissions | No user/role administration UI or authentication permission matrix was found in the reviewed UI source tree. **NOT PRESENT IN REVIEWED SOURCE.** |
| 40 | Electrical CAD — multi-page wiring design | EPLAN page navigator, drawing canvas, parts insert center, property overview and graphical preview | Navigate pages, insert device macros/parts, inspect properties and preview drawings | LibraryWorkspaceView provides equipment/model/provider catalogues and project equipment; no multi-page E-CAD sheet editor or parts-insertion canvas was found. **PARTIAL / CAD SCOPE GAP.** |
| 41 | Electrical CAD — control schematic | Electrical control schematic with symbol catalogue/tree, drawing page and virtual digitizer/component strip | Select symbols, place contacts/relays, wire circuits and choose catalogue items | ControlWorkspace is ladder-oriented; the general electrical control-schematic CAD editor and digitizer palette were not found. **PARTIAL / CAD SCOPE GAP.** |
| 42 | Protection + SLD | Annotated protection one-line with breaker/fault currents, ANSI function labels and trip/fault marks | Select relay/breaker, inspect ANSI elements and correlate fault current/operating state | SLD projection and Protection function/settings/coordination surfaces are present; equivalent integrated trip/fault overlay is not established. **PARTIAL HYBRID.** |
| 43 | Protection coordination | Feeder one-line, multi-device TCC plot, fault-type results matrix and coordination assistant | Select fault type/devices, compare TCC curves and inspect assistant guidance/results | ProtectionCoordinationStudyPanel supplies plot/table and Protection workspace supplies device/setting surfaces; a dedicated assistant interaction is not established. **PARTIAL.** |
| 44 | Control — function-block diagram | FBD canvas with project tree, editor tabs, connected blocks and signal wires | Insert blocks, connect signals, edit block parameters and navigate project | Control workspace and ladder canvas exist; dedicated FBD canvas, block palette and signal-routing interaction were not found. **PARTIAL — FBD GAP.** |
| 45 | Studies — transient time-step results | Time-series/column plot with variable selectors and generator-speed trace | Select horizontal/vertical variables, inspect time-step values and compare trace | TransientResultViewWidget has signal selection, time axis, chart and playback controls; arbitrary X-variable selection/column plot mode is not established. **PARTIAL.** |
| 46 | SLD + Inspector | Single-line drawing with right-side equipment properties, page selector/search and toolbars | Select equipment, filter/navigate page, inspect/edit engineering properties | SLDEditor, document tabs, ToolShelf and PropertiesPanelWidget provide source-backed counterparts. **SOURCE PRESENT at capability level; visual acceptance deferred.** |
| 47 | Protection coordination + SLD | Feeder one-line with protection coordination ribbon and multiple TCC curves | Select relay/device, configure settings and compare grading curves | Protection workspace and TCC/coordination panels are source-backed; integrated ribbon/one-line composition remains unverified. **PARTIAL HYBRID.** |
| 48 | Protection + SLD + Reports | Multiple windows showing TCC curves, feeder one-line and tabular results | Select study/device, compare curves, inspect results and open associated drawing | Protection TCC/coordination, SLD and ReportsWorkspaceView exist as separate surfaces; no combined multi-window workbench is established. **PARTIAL HYBRID.** |
| 49 | Control — function-block programming | FBD canvas with block catalogue, signal connections and I/O endpoints | Insert/select blocks, wire signals, assign I/O and inspect block properties | ControlWorkspace/LadderView is source-backed for ladder; dedicated FBD catalogue/canvas and I/O endpoint editing were not found. **PARTIAL — FBD GAP.** |
| 50 | Electrical CAD — control wiring | Electrical control schematic page with project/page navigator, symbol library and wire/component palette | Navigate pages, insert symbols, connect wires and edit circuit components | GridForge SLD/Control surfaces do not provide a general page-based E-CAD wiring editor. **PARTIAL / CAD SCOPE GAP.** |
| 51 | Studies — Short Circuit + SLD | Short-circuit device-duty one-line with fault annotations and a device-result dialog | Select faulted bus/device, inspect duty/current values and compare equipment rating | Short-Circuit study cases, results tables and report/export paths are source-backed; equivalent contextual one-line duty dialog is not established. **PARTIAL HYBRID; duplicate of #52.** |
| 52 | Studies — Short Circuit + SLD | Exact duplicate of #51 | Same interactions as #51; retained as a separate archive ordinal | Same source mapping as #51. **DUPLICATE OF #51; no additional unique-screen coverage.** |
| 53 | SLD + Inspector | One-line canvas with right-side engineering property grid and project/device context | Select device, edit engineering values and compare current/saved property values | PropertiesPanelWidget and Application-backed selection/read-model/command path are source-backed. **SOURCE PRESENT at capability level; visual acceptance deferred.** |
| 54 | Protection — breaker settings / selectivity | Breaker properties dialog with main, selectivity and ground-protection tabs and TCC curves | Switch protection tabs, edit settings and inspect associated curves | Protection function authoring, ANSI catalogue, Inspector and TCC panels exist; exact tabbed curve-dialog composition is not established. **PARTIAL.** |
| 55 | SLD — substation / IED mapping | Substation tree, graphical single-line editor, logical-node mapping table and IED properties | Navigate substation hierarchy, map logical nodes/IED services and inspect properties | ProjectPanelWidget tree, SLD canvas, TopologyWorkspaceView and Properties Inspector cover hierarchy/topology/properties; dedicated IED logical-node mapping table is not established. **PARTIAL — mapping surface gap.** |
| 56 | Reports — IEC 909 Short-Circuit report | Printable report with faulted-bus duty tables, branch contributions and breaker interrupting-current columns | Select/open/export report and inspect bus/branch/device duty evidence | ReportsWorkspaceView and `core/application/report_document.py` / Study export paths are source-backed; exact pagination, printed layout and IEC report presentation are not visually verified. **SOURCE PRESENT for report/export path; print-layout acceptance deferred.** |
| 57 | Control — automation function blocks | FBD canvas with solution/project explorer, grouped fault logic, signal links and HMI/project navigation | Navigate logic groups, inspect/edit blocks, connect signals and open HMI/project context | Control workspace provides ladder canvas, Inspector and diagnostics; grouped FBD logic and HMI navigation are not established. **PARTIAL — FBD/HMI GAP.** |

### Source reconciliation decisions and correction boundaries

1. **All 57 entries now have an individual row.** The matrix records intended workspace, observed component/layout, visible controls/interaction, GridForge source owners and a source status. Duplicate archive ordinals remain visible.
2. **Corrected earlier misclassifications:** #22 is the hybrid CYME network/study/control screen; #31 is transient result analysis; #10 is Merge & Sync; #39 is User Manager; #41 and #50 are electrical control-schematic CAD; #37 is electrical CAD; #56 is the Short-Circuit report. #29/30, #35/36 and #51/52 remain exact duplicate pairs.
3. **Source-backed presentation corrections already integrated on the #1696 foundation** include the ToolShelf initialization-order fix, canonical StyleTokens migration across SLD/Control/Protection/Studies/Reports/panels, semantic typography/control dimensions and shared action-strip styling. The four remaining ControlWorkspace dimensions and Study Case list/event dimensions are now token-backed with their prior effective values.
4. **No additional production UI geometry change is justified by this static pass.** The reviewed active surfaces no longer expose non-zero literal margin/spacing/min/max setters in the inspected composition files; remaining literal zero-margin roots are intentional composition boundaries. Altering stretch factors, chart ranges, table density, panel order or user-owned splitter sizes without rendered evidence would be speculative.
5. **The source gaps are functional product gaps, not cosmetic token defects:** dedicated FBD authoring; general multi-page electrical CAD; 3D cabinet design; user/role administration; project merge/synchronization; IED logical-node mapping; polar transient analysis; and some integrated multi-workspace compositions. They must remain explicit and be assigned to their owning workstreams before implementation. Do not simulate these features with static mock panels or duplicate Core/Application authorities.
6. **GUI comparison remains blocked:** PR #1696 is still open and Draft. No application launch, screenshot capture, test/import/compile/lint/CI/workflow/startup/runtime or numerical verification was performed. Source presence is not rendered acceptance.
7. **SH-11 remains PARTIAL.** The 57-entry reference-to-source inventory and static source reconciliation are complete for this pass; visual comparison, functional-gap disposition/ownership and authorized GUI acceptance remain open.


## SH-11 product-wide implementation directive — functional parity, homogeneity and ergonomics

The 57 images are a **functional product-requirements reference set**, not a request to copy screenshots or add disconnected visual mockups. GridForge's workbenches must implement the full set of applicable engineering and application functions represented by the references, while preserving the frozen Core → Application → UI architecture.

### Explicit capability backlog from the reference analysis

| Gap ID | Owning workbench / domain | Required implementation outcome | Reference evidence | Acceptance boundary |
|---|---|---|---|---|
| SH11-GAP-01 | Control | Dedicated Function-Block Diagram (FBD) editor: block catalogue, typed signal terminals, validated signal links, parameter/property Inspector, project hierarchy, undo/redo, persistence and execution/monitoring integration | 11, 14, 44, 49, 57 | Complete engineer workflow; not a static canvas; ladder and FBD remain coherent Control editors |
| SH11-GAP-02 | Electrical CAD / SLD | Multi-page electrical drawing capability where required: page/document navigation, symbol/device catalogue, wire/terminal editing, cross-reference and parts/property schedules; preserve distinction between power-system SLD and general electrical wiring CAD | 2, 37, 40, 41, 50 | Scope and Core model boundary approved before implementation; no forced conflation of E-CAD with SLD |
| SH11-GAP-03 | Electrical installation / panel design | 3D cabinet/panel design, equipment placement, panel/terminal schedule and synchronized references to electrical drawings | 9, 24, 32 | Dedicated product capability; no fake 3D panel using a 2D SLD canvas |
| SH11-GAP-04 | Administration / security | User and role administration, identity lifecycle, permission matrix, enable/disable and auditable access changes | 39 | Security-owned service and persistence; UI cannot invent authorization or bypass application boundary |
| SH11-GAP-05 | Project lifecycle / collaboration | Merge & Sync workflow with source/target comparison, Same/Modified/Add/Delete classification, conflict review, explicit row decisions, transaction/rollback and audit trail | 10 | Project lifecycle service and deterministic conflict semantics; not equivalent to save/open/duplicate |
| SH11-GAP-06 | Protection / IEC 61850 integration | IED and logical-node mapping, equipment association, service/data-point mapping and validation diagnostics | 55 | Protection/communication model ownership, stable IDs and validation; no UI-only mapping state |
| SH11-GAP-07 | Studies / transient results | Polar result analysis with time/contingency selection, magnitude/rank sorting, top-N selection, signal provenance and export | 31 | Reproducible archived study result; controls must operate on actual result data |
| SH11-GAP-08 | Cross-workbench composition | Integrated, linked SLD + Protection + Studies + Reports contexts, preserving independent domain ownership and selection/provenance | 3, 5, 19, 22, 25, 28, 29/30, 42, 47, 48, 51/52 | Shared navigation/context contracts and read models; no duplicate domain state or monolithic workspace |
| SH11-GAP-09 | Electrical CAD / reports | Installation/cable intersection and schedule analysis, IEC short-circuit report presentation and print/export layouts | 9, 56 | Calculations/results remain in Core/Application; reports are traceable projections with revision and study provenance |

### Mandatory cross-workbench acceptance requirements

Every workbench (Project, SLD, Control, Protection, Studies, Libraries, Reports and any new Administration/Electrical CAD/Panel Design surfaces) must satisfy all of the following:

1. **Homogeneous interaction language:** consistent shell, navigation, command/toolbar semantics, selection behaviour, context menus, keyboard shortcuts, status/diagnostic routing, Inspector patterns, table filtering/sorting, dialogs, confirmations, empty/error/loading states and undo/redo semantics. Domain-specific controls remain domain-specific; visual and interaction grammar is shared.
2. **Ergonomics:** task-oriented information hierarchy; predictable panel placement; resizable/collapsible/restorable regions; user-preserved splitter dimensions; keyboard-first operation; visible focus and accessible labels; sensible defaults; searchable catalogues; low-friction engineering data entry; clear units and validation feedback; no hidden destructive action.
3. **Functional completeness:** every visible control performs its advertised action; every editor supports the complete create/read/update/delete or domain-appropriate lifecycle; commands are validated at the Application/Core boundary; undo/redo, save/reopen, error recovery and provenance are implemented where applicable. No dead buttons, decorative controls masquerading as features, mock data, or UI-only engineering state.
4. **Engineering correctness and traceability:** equipment/terminal/connectivity and study/protection semantics remain in Core; orchestration, commands, lifecycle, events and read models remain in Application; UI owns only interaction and projection. Units, identity, revision, source evidence and archived results remain explicit.
5. **Cross-workbench continuity:** selection and context navigation must resolve to the same canonical object; diagnostics must deep-link to the responsible workspace/object; linked plots, reports and drawings must retain study/project/revision provenance.
6. **Responsive and dense-data usability:** large engineering tables, curves, diagrams and trees remain navigable; columns/labels do not truncate essential values; density is configurable where useful; scaling and window resizing preserve usability without hard-coded user-hostile dimensions.
7. **Verification discipline:** source-level checks first; tests and GUI acceptance only when authorized. Until PR #1696 is merged and GUI execution is authorized, do not claim rendered or interactive acceptance.

**Definition of done:** a reference is not considered implemented merely because a similar-looking panel exists. Its required engineering data, state transitions, validation, commands, persistence, navigation, accessibility and end-to-end workflow must be source-backed and subsequently accepted. The complete workbench suite is accepted only when these criteria are met consistently across all relevant workspaces.

**Status:** directive and gap backlog recorded; implementation not yet complete. SH-11 remains PARTIAL and is the umbrella reconciliation/acceptance tracker.

## Madhuri SH-11 contribution reconciliation — 2026-12-25 (PRs #2011–#2014)

| Source surface | Source correction integrated | Preserved authority / boundary | Remaining acceptance |
|---|---|---|---|
| Control/Ladder canvas symbols — ui/items/control_items.py | Replaced generic rectangle/raw type text with type-specific contact, coil, NOT, Boolean/function, timer, latch, interlock and undervoltage symbols. Existing projected energized state and port markers are retained. | Presentation-only; Core component identity, read-model projection, signal ports and Application commands remain authoritative. | Compare Control references 1, 11, 14, 44, 49 and 57 individually; inspect symbol geometry, labels, energized/selection/hover states and port alignment after GUI authorization. |
| Control Inspector — ui/control/control_inspector.py | Organized existing controls into independently scrollable Component, Logic, Actions, Signals and Diagnostics tabs. | Existing widgets, callbacks, validation, read-model refresh and immutable Application command paths retained. | Verify constrained sizing, tab/keyboard navigation, focus order and each reference. |
| Protection ANSI settings — ui/protection/protection_workspace.py | Wrapped only the dynamic selected-function settings host in an accessible, widget-resizing scroll area; navigation and Apply/Discard/status controls remain fixed. | Existing staged settings snapshot, validation and Application command path retained. | Compare Protection references 3, 5, 12, 16, 17, 28 and 54; validate long-form access and keyboard navigation. |
| Protection TCC and coordination — ui/protection/protection_engineering_panels.py | Added named vertical splitters between TCC curve/sample evidence and coordination plot/evidence table; minimum table heights and non-collapsible children. | Existing curve/Study read models, CTI/timing grades, evidence references and refresh paths retained. No new preference authority. | Verify resizing and durable layout preference integration; compare source references and dense evidence tables. |
| Protection measurement binding — ui/protection/protection_measurement_binding_editor.py | Wrapped explicit CT/PT/CVT RelayInput binding, persisted inventory and commissioning form in one accessible scroll viewport; status remains fixed. | Existing project guards, explicit channel/endpoint selection, ratio validation, unit conversion, polarity/revision evidence and Application commands retained. | Verify constrained-height workflow and compare relevant Protection reference controls. |

The four Madhuri PRs remain OPEN / DRAFT; changes were selectively reconciled onto the dedicated feature branch after confirming each production file matched the canonical #1696 base before the focused patch. This is source integration, not PR merge or GUI acceptance. No tests/imports/compilation/CI/workflows/startup/runtime/GUI/numerical checks were run.


### SH11-PROTECTION-SRC-04 — commissioning provenance visibility (Madhuri PR #2015; 2026-12-25)

| Source surface | Source correction integrated | Preserved authority / boundary | Remaining acceptance |
|---|---|---|---|
| Persisted CT/PT/CVT measurement-binding inventory and tooltip — ui/protection/protection_measurement_binding_editor.py | Each inventory row and tooltip now expose validated commissioning provenance. Schema-v1 explicitly remains LEGACY-UNQUALIFIED without assigning a unit basis; schema-v2 shows validated primary/secondary ratings and canonical units, polarity, phase/sequence, revision and commissioning-record identity; malformed records show INVALID; absent evidence shows NOT COMMISSIONED. | Read-only projection. Uses canonical ProtectionInstrumentCommissioning.from_dict() to validate the complete record before classifying schema-v2 as commissioned. No qualification, unit inference, record mutation or command-routing change. | Compare relevant Protection reference images; verify long-row readability, tooltip access and constrained-height behavior after GUI authorization. |

PR #2015 remains OPEN / DRAFT. The original patch's schema-version-only classification was strengthened during reconciliation so malformed schema-v2 fields cannot be presented as commissioned. Source-only; no tests/imports/compilation/CI/workflows/startup/runtime/GUI/numerical checks.


### SH11-PROTECTION-SRC-05 — RelayInput channel identity and diagnostics (Madhuri PR #2016; 2026-12-25)

| Source surface | Source correction integrated | Preserved authority / boundary | Remaining acceptance |
|---|---|---|---|
| Protection measurement-binding form — ui/protection/protection_measurement_binding_editor.py | Added read-only selected-input identity summary for RelayInput key, channel ID/name, physical source instrument/family, signal type, unit and phase/sequence. Choice labels identify the configured channel and instrument. Missing-channel, unresolved-source and family/signal mismatch candidates remain visible with explicit diagnostics and cannot enable Create. | Presentation-only. Existing Application configuration, binding validation, commissioning, persistence and command semantics remain authoritative. Retains #2014 scroll workflow and #2015 validated commissioning provenance. | Compare Protection references; inspect long identity messages, invalid candidate selection, create-button gating, tooltip and keyboard access after GUI authorization. |

PR #2016 remains OPEN / DRAFT. Reconciliation retained the earlier scroll/commissioning changes and made invalid RelayInputs selectable for diagnosis rather than hiding them. Source-only; no tests/imports/compilation/CI/workflows/startup/runtime/GUI/numerical checks.


### SH11-PROTECTION-SRC-06 — Function configuration navigation context (Madhuri PR #2017; 2026-12-25)

| Source surface | Source correction integrated | Preserved authority / boundary | Remaining acceptance |
|---|---|---|---|
| Protection function navigator — ui/protection/protection_workspace.py | Labels include ANSI code, configured name and element ID; accessible tooltip/description summaries expose enabled/blocked state, RelayInput-to-MeasurementChannel IDs and typed setting labels/keys. Persistent context line follows selected function; Relay overview restores physical relay selection. | Uses existing canonical Protection selection identity and Application-owned read model. No configuration mutation, validation, evaluation, persistence or command routing change. Preserves scrollable settings host from #2012. | Compare Protection reference images; verify keyboard and screen-reader descriptions, long summaries, selection restoration and layout after GUI authorization. |

PR #2017 remains OPEN / DRAFT. This integration preserves the already-integrated #2012–#2016 Protection workspace/editor changes. Source-only; no tests/imports/compilation/CI/workflows/startup/runtime/GUI/numerical checks.


## Control FBD runtime source reconciliation — 2026-12-25

| Surface | Source correction integrated | Preserved authority / boundary | Remaining acceptance |
|---|---|---|---|
| Core multi-program runtime — `core/control/engine.py`, `core/control/logic/engine.py` | Ladder and schema-v3 FBD graph engines evaluate on one timestamp in the existing Control cycle; external inputs route by global component identity; graph results are retained by program ID; FBD output bindings enter existing interlock and action-priority arbitration. | Reuses canonical LogicEngine, ControlActionBinding, ControlDecision, ControlCycle and Application dispatch. No second evaluator, scheduler, command manager or UI-owned runtime state. | Validate cycle scheduling, cancellation, physical readback, save/reopen, graph action bindings and engineer journey after tests/GUI authorization. |
| Project configuration and action-binding boundary — `core/control/configuration.py`, `core/application/services/control_service.py` | Action bindings may resolve to Ladder or FBD outputs; deserialization, incarnation validation, CRUD guards and project-fork UUID remapping support both. | Project-owned schema-v3 ControlConfiguration remains persistence authority; global component IDs and incarnation UUIDs remain unique. | Add FBD output-to-action authoring UI; inspect command undo/redo and project lifecycle integration. |
| Multi-program atomicity — `core/control/logic/engine.py` | Same-engine runtime checkpoints capture states, signals, enabled flags and evaluation clocks; a failed/cancelled program evaluation or failed coordinated reset restores all engines. | Checkpoint ownership and component-set checks prevent cross-engine/stale restoration. | Failure-injection acceptance deferred with tests; source-only implementation. |

**Status:** FBD execution path is now source-integrated but is not end-to-end accepted. Dedicated FBD canvas/Inspector, action-binding authoring UI, worker/readback journeys and authorized GUI acceptance remain open.


### SH11-PROTECTION-SRC-07 — Function-to-binding and commissioning navigation (Madhuri PR #2018; 2026-12-25)

| Source surface | Source correction integrated | Preserved authority / boundary | Remaining acceptance |
|---|---|---|---|
| Protection function Inspector — ui/protection/protection_workspace.py | Added accessible Review Measurement Bindings & Commissioning action; exact canonical function ID routes to existing Measurement Bindings tab, selects that function and reports when no eligible physical CT/PT/CVT input exists. Callback detaches on dispose. | Presentation-only route into existing Application-read-model-backed editor; no new selection/configuration/evidence authority. Preserves #2017 function navigation context. | Verify exact function selection, no-eligible-input feedback, keyboard action and lifecycle detach after GUI authorization. |
| Measurement Bindings Inspector — ui/protection/protection_measurement_binding_editor.py | Added exact function selection and selected-binding read-only commissioning detail. Eligibility now accepts CT/current for CT and PT/CVT/voltage for PT/CVT. Full schema-v2 record validated before COMMISSIONED; schema-v1 remains LEGACY-UNQUALIFIED; malformed evidence INVALID. | Preserves #2014 scroll, #2015 canonical inventory validation, #2016 channel identity diagnostics. No binding/commissioning mutation or decision eligibility change. | Verify persisted inventory detail, long evidence readability, tooltip and keyboard navigation after GUI authorization. |

PR #2018 remains OPEN / DRAFT. Source reconciliation preserved the previously integrated #2014–#2017 behavior. Source-only; no tests/imports/compilation/CI/workflows/startup/runtime/GUI/numerical checks.


**Commissioning form follow-through:** persisted schema-v2 evidence is validated through the canonical commissioning model before populating editable fields. Malformed values remain visible as INVALID and cannot flow through raw numeric conversion; replacement requires explicit user entry. This preserves legacy-unqualified handling and the read-only evidence summary. Source-only; acceptance remains open.
