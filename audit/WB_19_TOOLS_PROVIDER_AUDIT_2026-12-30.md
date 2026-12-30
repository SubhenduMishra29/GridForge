# WB-19 — Tools menu provider and utility ownership audit
**Date:** 2026-12-30  
**Canonical baseline:** SubhenduMishra29/GridForge PR #2022 head `db1a602d5866700085e76f6ef21a702a04946f6d`  
**Scope:** Native Tools menu, canonical action routing/catalogue, command palette, discipline Tool Shelf/ToolManager, workspace preferences, messages/diagnostics, and optional engineering plugins.

## Executive decision

The native Tools menu currently contains:
- **Command Palette** — implemented and routed through the canonical action catalogue/router.
- **Engineering utilities — provider unavailable** — disabled explanatory entry.
- **Preferences and diagnostics — provider unavailable** — disabled explanatory entry.

Do not enable the two unavailable entries as generic umbrella actions. Existing facilities are real but have distinct ownership and entry points. The source does not establish a single Engineering Utilities provider or a combined Preferences and Diagnostics provider. Creating a second menu-level settings/diagnostics implementation would duplicate current owners.

## Source evidence and ownership

### 1. Canonical action routing and command discovery
- `ui/core/action_router.py` is the single UI presentation dispatch boundary. It owns action registration/definitions, availability and checked-state providers, aliases and dispatch error handling. MenuPlugin must not create handlers or infer availability independently.
- `ui/core/action_catalog.py` provides immutable presentation metadata for application surface actions and editor-scoped tools. It defines `help.command_palette` and workspace/view actions; it is not a general engineering-utility provider.
- `ui/dialogs/command_palette.py` is the searchable action-discovery surface. `main.py` registers `help.command_palette` to the composition-owned `_open_command_palette` handler. This is a working source-level route; interactive ranking, shortcut, keyboard and accessibility acceptance remain pending.

### 2. Engineering tools
- `ui/editors/common/tool_shelf.py`, editor-specific tool definitions and `ToolManager` provide contextual engineering tools. The action catalogue creates stable editor-scoped action IDs from ToolDefinition metadata; the composition root binds each to its canonical editor runtime.
- Tool Shelf is intentionally contextual to the active discipline/editor, not a generic menu of all tools. Tool activation and tool settings are separate contracts. The existing Tool Settings region is presentation for the active tool's typed settings; it is not an application-wide utility registry.
- `ui/plugins/dwg_export_actions.py` contributes a specific optional drawing export action through the existing plugin/action boundary. It is not evidence of a general engineering utilities menu or a generic plugin-provided utility catalogue.
- Do not add a parallel global tool registry, duplicate ToolManager, or menu-local tool activation path.

### 3. Preferences
- `ui/workspace/workspace_preference_store.py` owns validated UI-only, schema-versioned preferences scoped to canonical workspaces. It stores region visibility and splitter sizes/proportions in QSettings; reset removes only one workspace's overrides. These are presentation preferences, not project engineering defaults or Core/Application state.
- `main.py` composes the store with workspace controller/realizer and editor preference adapters. No general Preferences dialog/provider or complete application settings catalogue was established in this scope.
- Project Defaults, Electrical Defaults and engineering configuration remain separate concerns; do not expose workspace presentation preferences as engineering defaults or write them into project packages/revisions.

### 4. Diagnostics
- `ui/panels/messages_panel.py` implements project-scoped messages/events/diagnostics presentation, including search, severity/stream/source filters, bounded history, selection context and guarded navigation.
- Application validation and domain diagnostics are projected into this surface through composition-owned routing. Diagnostic navigation resolves current typed targets and fails closed for stale/unavailable targets.
- This panel is a presentation/read surface, not a general diagnostics service, standards engine, logging configuration centre, or preferences manager. Preserve source-domain ownership and project/activation provenance.

## Menu disposition

| Menu entry | Source-backed owner | Disposition |
|---|---|---|
| Command Palette | Action catalog + UIActionRouter + composition handler | Keep enabled |
| Engineering utilities | Discipline Tool Shelf/ToolManager; specific optional plugin actions | Keep disabled as a generic umbrella; existing contextual tools remain available in their workspaces |
| Preferences and diagnostics | WorkspacePreferenceStore/WorkspaceController; MessagesPanel and diagnostic projections | Keep disabled as a combined umbrella; use existing dedicated surfaces |

The two disabled entries should remain explanatory. No generic umbrella handler, duplicate settings dialog, global diagnostic manager or all-discipline tool catalogue was added.

## Required future contracts

1. If a general Preferences surface is required, define a typed, versioned settings catalogue with explicit ownership and scopes (application, workspace, project, discipline, user). Route every mutation through the owning service and preserve workspace presentation preferences outside project engineering state.
2. If an Engineering Utilities launcher is required, make it a discovery projection over existing registered capabilities/actions. It must not own tool instances, duplicate ToolManager, or bypass UIActionRouter. Show discipline, availability, scope and provenance.
3. Keep Diagnostics as a projection of Application/domain evidence. Any new log/trace/diagnostic source must publish typed, project-scoped data through the established event/projection boundary; no second event bus or domain authority.
4. Define capability and authorization metadata before exposing privileged tools/settings. Disabled or unsupported actions must explain the missing provider and must not silently no-op.
5. Complete keyboard, focus, accessibility, active-workspace scoping and interactive acceptance for the existing palette, Tool Shelf, preferences and Messages panel before declaring the surfaces fully accepted.

## Explicit non-actions

- Did not alter the native Tools menu or enable its unavailable entries.
- Did not add menu-local action handlers, a second action/tool registry, a global utility framework, a preferences dialog, or a duplicate diagnostics manager.
- Did not move workspace preferences into Application/Core/project persistence.
- Did not change command palette, Tool Shelf, ToolManager, optional DWG plugin or MessagesPanel implementation.

## Verification boundary

Static source inspection and targeted architecture/register review only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, keyboard/accessibility or engineering acceptance checks were run.
