# A3.45 — Transformer 87T live evidence snapshot integration

Date: 2026-12-30
Canonical baseline: PR #2022 head `6cdafafee392d83a33446561250a45143b964a8d`.
Dependency: A3.43/A3.44 approval contract and persistence, selectively carried forward onto the refreshed baseline.

## Integrated evidence authorities

- Reconciled the A3.30/A3.31/A3.33 transformer winding-to-CT association resolver, persisted lifecycle record and read-only readiness projection.
- Reconciled the A3.36/A3.37 typed compensation/supervision evidence contract, lifecycle and canonical metadata persistence.
- Reconciled the A3.42 deterministic CT commissioning snapshot primitive.
- Extended immutable `ProtectionMeasurementBinding` metadata helpers to retain current and historical association lifecycle records.
- Added transactional Application commands to record a freshly resolved association lifecycle revision and explicitly invalidate an existing revision. Undo restores the exact previous immutable binding.
- Added `TransformerDifferentialCommissioningLiveSnapshotProvider`, composed over the active Protection configuration and authoritative Core Network. It requires:
  - an active project/activation scope;
  - a valid, current Core topology snapshot and positive topology revision;
  - the exact in-service transformer and an externally supplied authoritative transformer-revision provider;
  - explicit HV/LV transformer terminal roles and every configured current binding;
  - live CT P1/P2 connectivity resolution through `CTMeasurementAssociationResolver`, with the persisted side and primary-component fingerprint compared to the current connected components;
  - active, exact-match persisted winding-to-CT association lifecycle evidence and a READY read-only association projection;
  - a COMPLETE CT evidence snapshot with qualified CT commissioning records matching live CT identity, incarnation, ratings, ratio and polarity;
  - an ACTIVE, EVIDENCE_COMPLETE compensation/supervision contract with exact transformer incarnation and current scheme-configuration fingerprint.
- The provider creates deterministic association, CT, compensation and supervision fingerprints. The evidence revision is content-addressed from the complete live snapshot inputs so appending the approval audit record does not change the evidence being approved.
- Winding references are canonical compound terminal identities formed from the exact transformer ID and its explicitly declared HV/LV terminal role. The Core model represents transformer windings through explicit terminal roles rather than separate winding equipment objects; no winding side is inferred from ordering or names.
- Adapter scheme fingerprints exclude the adapter evidence envelope and the append-only 87T approval history. Approval snapshot fingerprints exclude only the approval-history envelope while including current adapter evidence, so changes to compensation/supervision evidence stale the approval without making the act of approving self-invalidating.

## Application integration

- The Application composition root now exposes transactional association lifecycle commands and an association command facade.
- 87T approval/revocation handlers are registered only when both the trusted organisational commissioning identity provider and an explicit transformer revision provider are supplied to `create_application`. There is no default, mock or synthesized transformer revision source.
- The same transformer revision provider is carried through `recover_application`.
- The approval command facade submits immutable commands through `Application.execute()`; the live provider re-resolves current evidence inside the Application service before authorization and persistence.
- If any required live evidence, topology, lifecycle, CT commissioning, adapter evidence, transformer revision or authorization provider is missing, stale or inconsistent, the approval path fails closed. Readiness remains evidence-only and cannot authorize ANSI 87T evaluation, trips or breaker operation.

## Scope boundaries

- No vector-group compensation matrix, phase-shift sign, ratio normalization, zero-sequence calculation, inrush/overexcitation/CT-saturation threshold, relay characteristic, trip logic or breaker action is invented or implemented.
- No independent process sensors or generic process instrumentation are introduced. The CT evidence snapshot consumes existing electrical CT measurement bindings and their commissioning records.
- No Core equipment/topology mutation occurs during live snapshot construction. Association record/invalidation are explicit Application transactions only.
- The existing generic transformer differential evaluator remains fail-closed.

## Reconciliation and verification

- Latest canonical #2022 head was fetched immediately before final comparison: `6cdafafee392d83a33446561250a45143b964a8d`.
- Compare against that exact head: 20 commits ahead, 0 behind; 20 changed files.
- Earlier A3.43/A3.44 contributions were selectively reconstructed onto this head; stale branches were not merged wholesale.
- Source fetch-back and Git compare only. No tests, imports, compilation, lint, CI, workflows, startup, runtime, GUI, persistence round-trip, numerical checks or protection execution were run.
- Draft contribution; review and engineering acceptance remain pending.
