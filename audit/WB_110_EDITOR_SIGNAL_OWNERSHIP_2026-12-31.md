# WB-110 — Editor splitter callback ownership audit and correction (2026-12-31)

## Status
**SOURCE CORRECTED — ACCEPTANCE DEFERRED.** This work closes one concrete remaining editor-lifecycle gap. It does not declare all workbench panel/editor signal ownership or coordinated shutdown source-complete.

## Scope and findings
- Re-fetched the authoritative continuation baseline at PR #2022 head `50c6e9a7c92248509872adc0260dee84a8b44207` and compared the current cumulative contribution PR #2201. The latter was 11 commits ahead and 0 behind that baseline when checked.
- Audited the canonical SLD, Control, Protection and Study editor splitter preference callbacks, EditorHost unregistration, the Properties Inspector's retained configuration-signal bindings, Study Cases polling teardown, and the UI update boundary's event-bus subscription.
- SLDEditor already retains exact splitter callback identities and disconnects only its own callbacks during editor teardown.
- ControlEditor, ProtectionEditor and StudyEditor connected anonymous lambdas to each splitter's `splitterMoved` signal without retaining callback identities or disconnecting them through the editor-host disposal contract. These callbacks captured the editor instance and emitted workspace preference notifications after the editor was no longer active.
- EngineeringEditorHost.unregister_editor() invokes `dispose_editor()` before removing/detaching the editor, providing the existing canonical teardown boundary. No new lifecycle owner or global disconnect operation was required.
- PropertiesPanelWidget already tracks its Application/configuration signal bindings and disconnects those exact pairs during runtime unbinding. StudyCasesPanelWidget retains and disconnects its exact Future polling callback. UIUpdateBoundary owns its ApplicationEvent subscription and removes its exact bound handler. These paths were preserved without duplicate cleanup.
- Ordinary panel-local child-control connections target methods on their owning panel or are between child QObjects within the panel tree; Qt's QObject lifetime disconnection remains the relevant owner boundary. This source audit is not proof of all runtime destruction orderings.

## Correction
- ControlEditor, ProtectionEditor and StudyEditor now retain each exact `(signal, callback)` binding for the editor instance.
- Replaced anonymous lambdas with a retained bound callback that emits the existing `workspace_preferences_changed` signal while the editor is live.
- Added idempotent `dispose_editor()` teardown for Control and Protection, and extended Study's existing disposal path to disconnect splitter callbacks before disposing its owned surface.
- Added explicit disposed-state exposure for EditorHost's existing registration guard.
- Disconnection is selective: only callbacks installed by that editor are disconnected. Already-removed Qt connections are treated as idempotent teardown; unexpected failures remain retained and are surfaced for retry. No shared signal is globally disconnected and no callback owned by another component is removed.
- No changes were made to SLDEditor because its exact callback registry and unbind path already satisfy this ownership contract.

## Verification boundary
- Changed editor files were fetched back and source anchors inspected.
- No tests, imports, compilation, lint/type checks, CI/workflows, startup, runtime, GUI, Qt event-loop, editor re-registration, splitter interaction, teardown fault-injection or memory-retention checks were run.
- Full inventory of every dynamically-created panel/editor connection and authorized event-loop acceptance remains open.
