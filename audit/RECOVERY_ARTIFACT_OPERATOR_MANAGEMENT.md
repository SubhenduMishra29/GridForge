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

- **Source-composed:** Application constructs and exposes one `RecoveryArtifactStore` using the same `~/.gridforge/recovery` directory configured on CommandManager; the Help menu launches the operator dialog.
- **Source-composed:** the dialog provides catalog discovery, read-only inspection, explicit export, confirmed discard, retention preview and confirmation-bound cleanup.
- **Still required:** define filesystem permission/failure feedback and process-restart acceptance.
- Do not mark operator discovery, maintenance, or recovery-shell acceptance complete until the UI journey and persistence behavior are verified.

## Verification boundary

Focused regression-test sources remain on the contributor branch and were not copied under the tests-later instruction. No tests, imports, compilation, lint, CI/workflows, startup, runtime, GUI or numerical checks were run.


## Retention confirmation integrity

- The operator dialog passes the exact artifact-path tuple shown in the reviewed preview to the destructive retention call.
- The store recomputes eligibility and compares it with that tuple immediately before deletion; if the set differs, the operation aborts without deleting files and requires a refreshed preview.
- This prevents a changed catalog from silently expanding the deletion set after confirmation. It does not claim protection against every concurrent filesystem mutation; process-restart and filesystem-permission acceptance remain open.
