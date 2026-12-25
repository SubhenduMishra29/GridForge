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
