# WB-111 — Remaining panel/editor callback ownership audit (2026-12-31)

## Status
**TWO SOURCE CORRECTIONS IMPLEMENTED — FULL INVENTORY / RUNTIME ACCEPTANCE OPEN.**

## Baseline and overlap
- Re-fetched canonical PR #2022 head: `50c6e9a7c92248509872adc0260dee84a8b44207`.
- Re-fetched cumulative Draft PR #2202 head: `5e9febeb59b5ee9d4fa5c7525a9f90ebf5670fc5`; it is 19 commits ahead and 0 behind the current #2022 head.
- Open PR search found #2202 as the only matching open callback/lifecycle contribution; no separate WB-111 overlap was found.
- WB-111 branch carries #2202 cumulatively and adds the two corrections below.

## Findings and corrections

### InstrumentationEditor splitter callbacks
- Canonical `ui/editors/instrumentation_editor.py` connected anonymous lambdas to each splitter's `splitterMoved` signal. Callback identity was not retained and the editor had no explicit owner-scoped callback teardown.
- Replaced lambdas with one retained bound callback and exact `(signal, callback)` pairs for every splitter.
- Added a disposal-request fence, disposed-state property and retryable `dispose_editor()` teardown. Only the exact callbacks installed by this InstrumentationEditor are disconnected. The existing owned-surface disposal is preserved and occurs after callback release.
- No global signal disconnection or additional lifecycle owner was introduced.

### TransientResultView playback timer
- The panel already owned a child QTimer, stopped it during clear/dispose, invalidated its playback session, and retained retryable cleanup steps for its external frame handler.
- The timeout callback was not explicitly retained/disconnected as part of that disposal contract.
- Now retains the exact bound timeout callback and disconnects that exact callback after stopping the timer, as a separate retryable cleanup step. Existing timer/session/frame callback ownership and presentation behavior are preserved.

## Reconciled paths left unchanged
- PropertiesPanelWidget's Application/configuration signal bindings are tracked and removed by its existing unbind path.
- StudyCasesPanelWidget's Future polling callback and ControlWorkspace scheduler callback are already explicitly retained and disconnected.
- UIUpdateBoundary and composition-root callbacks retain exact subscription/callback identities under their existing owners.
- SLDDocumentTabs, MessagesPanel, ElementListPanel and StudyInspector connections are predominantly child-QObject-owned or composition-bound callback references. The audit did not find a safe, independently callable owner-disposal contract for every binding in these widgets. Their external callback/router/selection-manager release semantics therefore remain explicit follow-up work; no speculative blanket disconnect or unowned teardown was added.
- TransientResultView's timer callback was the concrete timer gap corrected here; no new timer authority was introduced.

## Verification boundary
- Changed files and register entries were fetched back and source-inspected.
- No tests, imports, compilation, lint/type checks, CI/workflows, startup, runtime, GUI, Qt event-loop, panel/editor replacement, teardown fault-injection or memory-retention checks were run.
- Full dynamic panel/editor callback inventory, external callback/router unbind ownership, and authorized runtime acceptance remain open.
