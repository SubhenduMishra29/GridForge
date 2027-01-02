# CAD-04 — Drawing Manager DWG journal recovery

Date: 2027-01-02
Working base: balance/engineering-workbench-continuation-2026-12-25

## Integrated source

- Added a project-scoped **Recover DWG Export…** action to the existing Drawing Manager.
- The engineer selects the output directory; DWGExportWorkflow.inspect_recovery performs read-only journal inspection.
- Only recoverable journals for the dialog's captured active project are offered for action. Journals from another project and invalid/non-recoverable journals are not opened or modified.
- Each eligible journal requires an explicit Complete, Rollback or Cancel decision.
- Completion and rollback reuse DWGExportWorkflow.recover_journal and ApplicationDrawingRegisterAdapter callbacks. The UI does not mutate the Drawing Register or create a parallel persistence path.
- The active project/activation scope is checked before each journal. A project change stops processing; remaining journals are left untouched.
- Updated the DWG README with operator-facing recovery semantics.

## Boundaries

- The action is an operator control over the existing journal state machine, not an automatic recovery/replay mechanism.
- It does not promote legacy or invalid journals to recoverable status.
- It does not bypass exact artifact identity/hash checks or Application Drawing Register compensation.
- Recovery remains source-implemented only; no filesystem recovery was executed.

## Verification and acceptance

Source fetch-back/static inspection only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, filesystem recovery, Application persistence, ODA conversion, numerical or engineering acceptance checks were run.