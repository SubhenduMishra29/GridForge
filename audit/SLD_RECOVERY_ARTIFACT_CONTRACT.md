# GridForge V2 — Durable Recovery Artifact Contract

**Work item:** SLD recovery follow-through / Application recovery artifact integrity  
**Baseline:** canonical PR #1696 workbench branch, commit `1f9f1f922e08bb10728c3a147a92701a2138a0d3`  
**Implementation stream:** Madhuri fork  
**Date:** 2026-12-25

## Existing recovery workflow retained

The #1696 baseline already contains a staged replacement-Application workflow. `recover_application()` composes a fresh Application, opens the canonical saved project package, synchronizes and validates the restored presentation collection and workspace/SLD projections, then invokes the composition owner's commit callback. `recover_application_shell()` keeps the candidate hidden until validation and reveals it before hiding the previous shell. The degraded Application remains available as a read-only diagnostic reference.

This contribution does not duplicate or replace that flow. It hardens the separate volatile recovery-artifact contract.

## Artifact contract

- The canonical saved project package remains the only automatic recovery source. Volatile draft snapshots are diagnostic/recovery evidence and are **never automatically replayed** into Core or a replacement Application.
- New artifacts use `gridforge.recovery-snapshot.v2`.
- The outer record carries a SHA-256 for the snapshot and a second SHA-256 for the complete artifact envelope (excluding the envelope digest field itself). Both digests use deterministic canonical JSON encoding.
- The Application snapshot carries its own schema and the active project ID, canonical project path when available, activation generation, active SLD document ID, and document-scoped draft network state.
- `inspect_recovery_artifact(path)` reads a detached inspection record without mutating the Application. It rejects malformed JSON, unsupported schema, non-DEGRADED records, malformed scope identity, snapshot tampering and envelope tampering.
- Existing v1 artifacts remain inspectable as `LEGACY_UNVERIFIED`; they are not falsely promoted to verified evidence.
- The inspector returns a recursively read-only snapshot mapping and does not offer an apply/replay operation.
- Integrity semantics: the SHA-256 values detect accidental corruption or edits that do not also recompute the checksums. Because the digests are stored in the same artifact, they are not a digital signature or protection against a deliberate editor who can rewrite both payload and digests.

## Regression coverage deferred

Contributor regression-test sources for v2 artifact persistence and verification, project/document scope retention, snapshot tampering, envelope tampering, v1 legacy classification, and the no-replay boundary were reviewed but not copied under the tests-later instruction. Test authoring and execution are deferred.

## Acceptance still deferred

- Interactive operator flow to locate and inspect an artifact after process restart.
- Explicit export/discard lifecycle and retention/cleanup policy for old artifacts.
- Functional verification of artifact durability across process restart and filesystem failure modes.
- Recovery shell UI acceptance, save/reopen, undo/redo and full SLD engineer journey.

No tests, imports, compilation, lint, CI/workflows, startup, runtime, GUI or numerical checks were run.
