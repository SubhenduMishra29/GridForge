# WB-112 — Element List external binding ownership

Date: 2026-12-31

## Baseline and scope

Implementation branch was created from canonical PR #2022 continuation head
`71f88869b5babe4418c92d7ba19982e78aefe969`, freshly fetched during this batch.
The audit focused on the Element List selection-manager and document-activation
bindings, which are external references retained by the panel widget.

## Findings

- `ElementListPanelWidget` previously did not initialize `_selection_domain`
  or `_document_activator` in its constructor. Its row-selection path could
  therefore read state that had not yet been established by a binding call.
- Selection-manager replacement rediscovered the old signal from the old
  manager, attempted a disconnect, swallowed disconnect failures, and then
  discarded the old manager reference. The exact signal object used for the
  connection was not retained.
- The document activator had an unbind method, but there was no consolidated
  widget-level disposal contract.
- MainWindow binds the document activator to the canonical project/document
  activation callback. The source audit did not establish an authoritative
  panel-host destruction callback that invokes ElementListPanelWidget disposal.
  Therefore this batch adds the widget contract but does not invent a global
  teardown hook.

## Implementation

- Initialize the selection domain to the existing node default and the
  document activator to `None`.
- Retain the exact `selection_state_changed` signal object alongside its
  manager when connected.
- Add `unbind_selection_manager()`, disconnecting only this panel's exact
  callback from that retained signal.
- Add idempotent `dispose()`, which releases selection-manager and document
  activator references and clears the read-only row projection.
- Reject new selection-manager/document-activator bindings after disposal.
- Preserve the existing exact project/document activation and generation checks
  before a row can request canonical selection.

## Ownership boundary / remaining work

The panel now exposes a deterministic owner-scoped release operation. The
composition/panel-host owner must be identified before wiring disposal into
runtime panel destruction. Logical PanelManager lifecycle and Qt widget
ownership are separate contracts; no coupling was introduced between them.

MessagesPanelWidget and StudyInspectorWidget remain under audit. MessagesPanel
retains diagnostic router, selection manager, locator, document activator and
routed handlers; StudyInspector owns embedded presentation widgets and its
nested dashboard lifecycle requires an explicit owner trace. SLD document-tab
implementation path was not resolved in this batch.

## Verification

Changed source and register files were fetched back for static inspection.
No tests, imports, compilation, lint/type checks, CI/workflows, startup, runtime,
GUI, Qt event-loop, sender-destruction, repeated-disposal or fault-injection
checks were run. WB-112 is a source correction, not runtime acceptance.
