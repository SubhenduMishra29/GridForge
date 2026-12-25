# Recovery Artifact Operator Management

**Status:** Source implementation added on the synchronized SH-12 contribution branch; operator workspace integration and acceptance remain open.

## Contract

- Reuses `core.application.recovery.inspect_recovery_artifact` as the sole schema, checksum, scope and immutable-snapshot inspector. No duplicate verification implementation is introduced.
- `RecoveryArtifactStore` discovers JSON artifacts in the Application-owned volatile recovery directory and retains malformed/unreadable artifacts as visible catalog entries.
- Inspection is detached and read-only. A recovery artifact is diagnostic evidence only; it is never automatically replayed, applied to Core, or substituted for the canonical project package.
- Export is explicit, verifies the source and exact staged bytes, refuses overwrite, and requires a destination outside the managed directory.
- Discard requires explicit confirmation and is restricted to a regular JSON file directly managed by the recovery directory.
- Retention defaults to 30 days / 100 artifacts. Preview is the default; cleanup only considers artifacts that pass the canonical inspector. Unreadable evidence is preserved.

## Integration still required

- Compose the store from the Application-owned recovery directory and expose it through the existing recovery status/workbench boundary.
- Add recovery-required operator UI for catalog, inspection, export, discard confirmation and retention preview.
- Define filesystem permission/failure feedback and process-restart acceptance.
- Do not mark operator discovery, maintenance, or recovery-shell acceptance complete until the UI journey and persistence behavior are verified.

## Verification boundary

Focused source regression tests are authored but not executed. No imports, compilation, lint, CI/workflows, startup, runtime, GUI or numerical checks were run.

## Application composition update — 2026-12-25

`Application` now creates one `RecoveryArtifactStore` for its own `~/.gridforge/recovery` directory and passes that exact directory to `CommandManager.configure_recovery()`. The read-only `Application.recovery_artifact_store` property exposes the store to the presentation composition boundary. This avoids a second directory setting and keeps artifact persistence and operator discovery aligned.

The store is lazy: constructing an Application does not create the recovery directory. Filesystem access occurs only when catalog/maintenance operations are invoked. No Qt/UI imports were added to Core/Application.

Still open: connect this Application-owned property to the existing recovery-required presentation/workbench flow, then implement the operator surface and acceptance. Do not create a parallel recovery shell or auto-replay artifacts.

## Presentation/workbench operator surface — 2026-12-25

Added `ui/dialogs/recovery_artifact_manager.py` and routed it through the canonical action catalog as Help → Recovery Artifact Evidence. The dialog is created lazily on demand and receives the Application-owned `recovery_artifact_store` through the composition root and `PluginContext.services`. It provides catalog refresh, canonical inspection, explicit export, confirmation-gated discard, retention preview and separately confirmed cleanup. Before destructive retention cleanup it recomputes the preview; if the catalog changed, it requires the operator to review the refreshed list and confirm again.

No artifact can be applied/replayed. The dialog does not replace `recover_application_shell()` or the canonical project-package recovery flow. The remaining boundary is the degraded-session/recovery-required trigger and end-to-end operator acceptance; the evidence manager is currently an explicit Help action.
