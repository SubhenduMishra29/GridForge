# Native menu and two-row toolbar icon audit — 2026-12-31

**Baseline:** PR #2022 continuation branch `balance/engineering-workbench-continuation-2026-12-25`, head `f41db6a121c40ddb0701c801061e2e32f1922c75`.
**Scope:** Native menu bar, first/top toolbar row, second/contextual toolbar row, icon resolution and icon-to-action mapping.
**Disposition:** SOURCE REVIEW COMPLETE FOR THIS PASS; ICON PLACEMENT / ARTWORK COVERAGE OPEN. No visual acceptance claimed.

## Findings

### 1. Native menu bar — icon placement still pending
- `ui/plugins/menu_plugin.py` composes the native hierarchical menu sequence and routes leaf actions through `UIActionRouter`.
- Menu QAction construction sets object name, tooltip/status tip, checkable state, enabled/checked state, shortcut and dispatch callback, but does not set an icon.
- `MenuActionSpec` has no icon/icon identifier field, and `MenuPlugin.initialize()` has no shared icon-provider dependency.
- Required: define canonical action-ID to icon-ID mapping or resolve existing action metadata; reuse `ToolIconAdapter` / `SymbolRegistry` where appropriate; use standard Qt icons only for genuine generic commands. Preserve hierarchy, shortcuts, state, accessibility and router ownership.

### 2. First toolbar row — partial icon implementation
- First row comprises project-command and workspace-navigation toolbars.
- `MainWindow.configure_project_command_toolbar()` accepts an icon provider and sets an icon only when a non-null icon is returned. Verify all New/Open/Save/Save As/Undo/Redo artwork.
- `MainWindow.configure_engineering_chrome()` creates workspace navigation actions as text-only actions; it has no icon-provider argument and assigns no icons to SLD, Control, Protection, Studies or navigation aliases.
- Required: audit every first-row action; assign correct consistent icons from canonical artwork; retain readable project/revision/save state, shortcuts, routing and accessible names.

### 3. Second toolbar row — icon path exists, coverage is not proven
- `MainWindow.configure_contextual_toolbar()` accepts an icon provider and requests artwork for canonical action definitions. It is icon-only at 18 px but permits text fallback where artwork is missing.
- SLD equipment actions are grouped by ToolDefinition category. This does not prove every action has correct artwork.
- The right utility rail is a separate surface and is not the second top row.
- Required: enumerate all contextual actions per workspace; map tool/action IDs to correct SymbolRegistry/PaletteSymbolAdapter/ToolIconAdapter artwork; identify missing, duplicate, generic, wrong-category or ambiguous icons; inspect order, separators, enabled/disabled/checked states, DPI, tooltips and text fallback.

## Required icon placement matrix

| Surface | Current source status | Outstanding work |
|---|---|---|
| Native menu bar | No QAction icon assignment | Canonical semantic mapping and native menu icons |
| First row — project commands | Conditional icon-provider path | Verify complete/correct artwork |
| First row — workspace navigation | Text-only | Add appropriate SLD/Control/Protection/Studies/navigation icons |
| First row — project state | Text label | Retain as readable status, not a command icon |
| Second row — contextual commands | Icon-provider path; text fallback permitted | Complete per-workspace icon coverage and semantic correctness |
| Right utility rail | Separate surface with standard-icon/glyph fallback | Keep separate from first/second top-row audit |

## Acceptance and constraints
- Do not guess icons from labels; verify action semantics and canonical artwork.
- Keep `UIActionRouter` as the only dispatch/state authority. Do not add a second toolbar manager, action catalogue, icon registry or command handler.
- Preserve the 14-menu native sequence and first-row/second-row separation.
- Static source review only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, screenshot comparison or DPI acceptance were run.
- Status remains OPEN / NOT ACCEPTED until mapping is implemented and native menus and both toolbar rows are visually checked against the engineering workbench reference.


## Implementation progress — 2026-12-31 follow-up

- `MenuPlugin._populate_menu()` now consults the shared `action_icon_provider` from the existing `PluginContext.services` for each routed menu action and applies a non-null icon. It does not create a new icon registry or dispatch path.
- The composition root now supplies the existing `_action_icon` resolver through that service. Native menu icon rendering is therefore connected to the same `ToolIconAdapter` / `SymbolRegistry` source used by the contextual toolbar. This is a provider integration, not proof that every menu action has mapped artwork; menu actions without canonical `icon_id` or tool mapping still have no icon.
- `MainWindow.configure_engineering_chrome()` now accepts an icon provider for workspace navigation actions and displays supplied icons beside labels. The composition root currently maps the existing canonical Libraries and Reports action definitions. Project and Instrumentation navigation still fall back to text pending explicit semantic artwork mappings. SLD/Control/Protection/Studies are currently represented in the Modes menu, not these navigation buttons.
- The first-row project-command toolbar retains its existing conditional icon-provider behavior; artwork coverage still needs an action-by-action inventory.
- Second-row contextual toolbar remains wired through the same resolver; action-by-action coverage remains open.
- No tests/imports/compilation/CI/startup/runtime/GUI/DPI checks were run. All visual acceptance remains pending.


## Semantic icon coverage pass — 2026-12-31

- Added stable semantic glyph IDs to the existing GENERIC_TOOL_GLYPHS catalogue for application commands, project lifecycle, edit/history, panels, navigation, reporting, workspace modes and help actions. This keeps the existing ToolIconAdapter resolver as the sole presentation path and does not borrow unrelated equipment symbols.
- Added explicit ActionDefinition.icon_id metadata for the surface actions used by the native menus. Existing _COMMON actions retain their declared icon IDs (Select/Move/Pan/Zoom/Fit/Copy/Paste/Delete/Undo/Redo); project-level undo/redo now also declare explicit icon IDs.
- Static inventory of default_menus() found 49 routed menu leaf actions across the 14 top-level menus. The routed menu leaves now resolve through either explicit surface icon_id metadata or existing common action icon metadata. Disabled provider-unavailable placeholders intentionally remain iconless and disabled; no artwork is fabricated for unavailable functions.
- The MainWindow-owned Edit Mode and Study Mode actions now request semantic glyphs through the same navigation icon provider. The first-row navigation provider now supplies Project, Instrumentation, Libraries and Reports icons; the SLD/Control/Protection/Studies mode entries also receive their respective icons. The toolbar retains readable labels beside icons.
- First-row project commands (New/Open/Save/Save As/Undo Project/Redo Project) already use the shared _action_icon resolver and now have semantic glyphs for every listed action.
- Second-row SLD common actions resolve from existing common action icon IDs; discipline-specific tool actions continue to resolve from ToolDefinition metadata and exact SymbolRegistry identities. Missing or unresolvable equipment artwork must still be reviewed against the actual reference pack; fallback glyph presence is not visual acceptance.
- Static source inventory only. No tests/imports/compilation/CI/startup/runtime/GUI/DPI checks. Visual consistency, icon legibility and reference-pack comparison remain OPEN.


## Second-row tool identity coverage — 2026-12-31

- Static inventory of the default tool factory registry found 27 tools. All 27 have an icon source: 7 interaction/placement tools resolve from GENERIC_TOOL_GLYPHS and the remaining equipment tools have exact matching IDs in the built-in SymbolRegistry catalogue (22 symbol definitions).
- The action glyphs were separated into GENERIC_ACTION_GLYPHS rather than being mixed into GENERIC_TOOL_GLYPHS. This is important because contextual_tool_definitions uses GENERIC_TOOL_GLYPHS to classify tool IDs; application action IDs must not silently change equipment/tool classification.
- ToolIconAdapter now resolves tool identity only against GENERIC_TOOL_GLYPHS or the exact declared SymbolRegistry icon ID, while routed application actions can resolve GENERIC_ACTION_GLYPHS through icon_for_icon_id. This preserves exact tool-vs-action identity and avoids accidental fallback to unrelated equipment artwork.
- This establishes static identity coverage, not artwork approval: built-in symbol definitions have separate geometry/terminal-anchor/source-use review states, and their small toolbar renderings still require comparison against the approved reference pack and normal/high-DPI visual inspection.
