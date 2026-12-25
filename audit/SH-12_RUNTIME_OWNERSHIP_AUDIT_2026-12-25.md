# SH-12 — Application lifecycle callback ownership

Date: 2026-12-25  
Implementation branch: `work/sh12-lifecycle-callback-ownership-20261225`  
Base: PR #1696 head `1f9f1f922e08bb10728c3a147a92701a2138a0d3`

## Scope

Source-only correction of callback retention in `ProjectLifecycleService` when an `Application` is shut down. The change is deliberately owner-scoped: it must detach callbacks installed by the shutting-down Application without clearing constructor-supplied callbacks or callbacks installed by another owner.

## Corrections applied

- Added owner tracking for project-state activators, presentation activators, and post-network activators.
- Added `ProjectLifecycleService.detach_callbacks(owner)`, which removes registrations by object identity and rebuilds the effective callback chain.
- Preserved existing project-state composition and reverse-order compensation semantics, including the legacy ownerless composition path.
- Added owner tracking for Protection, Protection Runtime, and Control snapshot providers configured by the composition root.
- Extended `PresentationConfigurationSnapshot` so transactional presentation rollback restores the base callback and owner-registration ledgers, not only the currently effective callback.
- Updated Application registration sites to pass `owner=self`; updated bootstrap snapshot-provider registration to pass `owner=application`.
- Updated `Application.shutdown()` to detach its lifecycle registrations before shutting down owned executors and service callbacks.
- Detachment restores prior/base providers and callbacks rather than globally clearing lifecycle configuration.

## Source disposition

| Area | Disposition |
|---|---|
| Project-state activator ownership | SOURCE-CORRECTED — VERIFICATION DEFERRED |
| Presentation activator ownership | SOURCE-CORRECTED — VERIFICATION DEFERRED |
| Post-network activator ownership | SOURCE-CORRECTED — VERIFICATION DEFERRED |
| Protection / Protection Runtime / Control snapshot-provider ownership | SOURCE-CORRECTED — VERIFICATION DEFERRED |
| Application shutdown integration | SOURCE-CORRECTED — VERIFICATION DEFERRED |
| Full Application callback inventory and disposal | OPEN |
| Idempotent shutdown and service detach semantics | OPEN |
| Runtime/rollback lifecycle acceptance | DEFERRED |

## Remaining source audit

The current correction does not claim complete Application disposal. Further source reconciliation is required for any Application-capturing callbacks held through project-state validation, project persistence/duplication, presentation-collection providers, SLD service attachment, and other attached services. The SLD service's Application back-reference and shutdown idempotence also require explicit review before SH-12 can close.

## Verification boundary

Only GitHub source fetch-back and textual diff inspection were performed. No tests, imports, compilation, CI/workflows, application startup, runtime, GUI, or numerical checks were run. PR #1696 remains unmerged; this work is isolated on the branch above and has not been merged.

## Follow-on correction — bootstrap and SLD ownership

- The bootstrap-created `activate_network`, loader, saver, project duplicator, project-state activator, and candidate validator are now registered as callbacks owned by the Application that composed the lifecycle service. `detach_callbacks(owner)` releases those exact callback references by identity while preserving any later replacement callback.
- `create_application` now passes `callback_owner=application` when constructing `ProjectLifecycleService`.
- `SLDService.attach_application` now validates before changing its owner reference and rejects attachment to a different live Application.
- Added identity-guarded `SLDService.detach_application(application)`; it detaches the active document and clears the Application back-reference only when the supplied Application is the current owner.
- `Application.shutdown()` invokes SLD detachment after removing its lifecycle registrations.

## Updated source disposition

| Area | Disposition |
|---|---|
| Bootstrap loader/saver/network activation/duplicator/validator callback ownership | SOURCE-CORRECTED — VERIFICATION DEFERRED |
| SLD service Application back-reference | SOURCE-CORRECTED — VERIFICATION DEFERRED |
| SLD document detachment on Application shutdown | SOURCE-CORRECTED — VERIFICATION DEFERRED |
| Remaining callback inventory and shutdown idempotence | OPEN |


## SH-12 follow-on — preserve base activation mode (2026-12-25)

- Extended PresentationConfigurationSnapshot to retain the base post-network activation mode. Ownerless configuration, snapshot restoration, and owner detachment now restore the configured base mode instead of silently forcing READ_ONLY_ACTIVATION_AUDIT.
- Source fetch-back confirms the bootstrap callback-owner parameter, owner ledger, exact-identity release path, and base-mode snapshot field are present. No runtime or test verification was performed.


## SH-12 follow-on — serialized idempotent Application shutdown (2026-12-25)

- Added an Application-owned re-entrant shutdown lock and completion flag. Concurrent shutdown calls are serialized; calls after successful completion return without repeating teardown.
- Teardown completion is recorded only after callback detachment and all executor/orchestrator shutdown paths return. If a teardown operation raises, the completion flag remains unset so a later call can retry the idempotent detach/shutdown operations.
- Source inspection confirmed the shutdown method now has a single correctly indented lock/guard boundary and preserves nested finally-based executor cleanup. No tests, imports, compilation, CI, startup, runtime, GUI, or numerical checks were run.
- Status: SOURCE-CORRECTED — VERIFICATION DEFERRED. Confirm idempotence of every delegated service close/unbind operation and partial-failure retry behavior in a later source audit; SH-12 remains OPEN.


## SH-12 shutdown retry semantics — wait escalation (2026-12-25)

- Refined the completion guard so `shutdown(wait=False)` does not mark teardown fully complete. A later `shutdown(wait=True)` is allowed to re-enter the serialized, owner-checked cleanup path and wait for worker termination. Calls after a successful waiting shutdown remain no-ops.
- Source review of the owner-checked unbind methods in MeasurementChannelService, InstrumentationWiringService and TemperatureInstrumentService found them repeat-safe: they clear only a matching callback and return false when it is already absent or has been replaced. Executor and orchestrator close retry behavior remains a source-review item; no execution checks were run.
- Status: SOURCE-CORRECTED — VERIFICATION DEFERRED. Confirm delegated close semantics and partial-failure retries before SH-12 closure.
