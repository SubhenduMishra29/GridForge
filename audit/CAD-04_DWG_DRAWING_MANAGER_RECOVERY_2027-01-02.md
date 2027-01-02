# CAD-04 — Drawing Manager DWG recovery integration

Date: 2027-01-02

## Baseline and branch discipline

- Authoritative continuation baseline: PR #2022 head `046db93b59e8c751e93757935187c4148596a710`.
- Implementation branch: `cad/dwg-drawing-register-recovery-20270102`, created from that exact SHA in the Madhuri fork.
- Target continuation branch: `balance/engineering-workbench-continuation-2026-12-25`.
- No root `main` commit or merge was made. Existing DWG drafts #2275–#2278 remain separate and untouched.

## Source audit

The baseline already contains the canonical immutable Drawing Register, the Application `SetDrawingRegisterCommand`, `ApplicationDrawingRegisterAdapter` with idempotent commit/compensation callbacks, and schema-v2 DWG export recovery journals. `DWGExportWorkflow.inspect_recovery()` validates journal structure and artifact size/SHA-256 without mutation. `recover_journal()` requires explicit completion or rollback and replays the exact Application callback where the journal records a commit attempt.

The gap was the engineer-facing route: `DrawingManagerDialog` exposed export, refresh, source navigation and record removal, but did not expose the existing journal inspection/recovery contract. Operators otherwise had to invoke the recovery API outside the Drawing Manager.

## Implemented

- Added **Recover DWG Export…** to the existing Drawing Manager.
- The engineer selects the output directory; the UI invokes read-only journal inspection.
- Only recoverable schema-v2 journals scoped to the currently active project are offered for action. Other-project journals are not opened. Invalid, mismatched, legacy, and same-project non-recoverable journals remain untouched and are reported.
- Each eligible journal requires an explicit **complete** or **rollback** decision, with Cancel available to stop.
- Reuses `ApplicationDrawingRegisterAdapter.callbacks()` for idempotent Application commit and exact compensation. No direct register or project-file mutation was added.
- Rechecks the captured project scope before each journal. A project switch stops processing and leaves remaining journals untouched.
- Updated the DWG plugin README and engineering registers.

## Safety boundaries

- Completion and rollback still rely on `DWGExportWorkflow.recover_journal()` as the authority for journal validation, file identity, size/hash verification, compensation ordering and terminal-state protection.
- Recovery is not automatic at startup or export time.
- A stale source revision, unavailable Application register service, ambiguous journal, callback failure, or artifact mismatch remains fail-closed.
- This does not establish successful recovery on a live filesystem, Application save/reopen behavior, or CAD interoperability.

## Verification

Exact source fetch-back only. No tests, imports, compilation, lint/type checks, CI/workflows, startup, runtime, GUI, file-system recovery, Application persistence, ODA conversion, numerical or engineering acceptance checks were run.
