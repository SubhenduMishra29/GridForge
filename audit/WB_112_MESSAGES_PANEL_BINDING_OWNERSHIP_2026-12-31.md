# WB-112 — Messages panel external navigation binding ownership (2026-12-31)

## Status
**MESSAGES PANEL OWNER-SCOPED RELEASE CONTRACT IMPLEMENTED — COMPOSITION INVOCATION / FULL INVENTORY / RUNTIME ACCEPTANCE OPEN.**

## Baseline and overlap
- Re-fetched canonical PR #2022 head: `d9f9479cb4b136582c6e4270a5c1bfe44bec3bb5`.
- Re-fetched current canonical `ui/panels/element_list_panel.py`: it already contains `unbind_selection_manager()` and `dispose()`. The Element List ownership correction is therefore present in the latest baseline and was not duplicated in this continuation.
- Earlier Draft PR #2204 is based on `71f88869b5babe4418c92d7ba19982e78aefe969`; comparison against the current #2022 head reports 5 commits ahead / 36 behind. Its Element List change must be reconciled against the already-present canonical implementation before any integration. It is not treated as current or mergeable.
- No canonical-main commit or merge was performed.

## MessagesPanelWidget findings and correction
- The panel retains external `selection_manager`, diagnostic locator, document activator, diagnostic router, and Control/Protection routed handler callables.
- The prior implementation exposed bind operations but no symmetric owner-scoped unbind/dispose contract for these retained external references.
- Added an explicit disposed-state fence and read-only `is_disposed` property.
- Added `unbind_diagnostic_navigation()`, with optional identity checks so an older owner cannot clear a replacement binding.
- Added `unbind_diagnostic_navigation_router()`, with optional exact router identity matching.
- Added `unbind_routed_diagnostic_handler()`, with optional exact handler identity matching per workspace.
- Added idempotent `dispose()` that clears only external navigation references/handlers and retained routed navigation payloads; it does not mutate Application/Core state.
- Rejects new navigation/router/handler bindings and routed-diagnostic updates after disposal; navigation becomes non-actionable and direct navigation callbacks are fenced.
- Existing Qt connections among child widgets remain QObject parent/child owned. No blanket signal disconnection was added.

## Lifecycle boundary still open
- This change establishes a widget-level release contract only. The concrete composition/presentation owner invocation path for MessagesPanelWidget disposal has not yet been established.
- Do not assume PanelManager/PanelInstance destruction owns this QWidget: their documented lifecycle boundary is logical PanelBase state and does not establish Qt widget disposal.
- Next audit must trace the actual workspace/dock/panel presentation owner and prove its destruction callback before wiring `dispose()`.
- StudyInspector and SLD document-tabs remain separate ownership investigations; no speculative cross-widget teardown was added.

## Verification boundary
- Source was fetched back after update and inspected for the new methods and disposed-state guards.
- No tests, imports, compilation, lint/type checks, CI/workflows, startup, runtime, GUI, Qt event-loop, panel replacement, fault-injection, deleted-sender, or memory-retention checks were run.
- This is not lifecycle/runtime acceptance.
