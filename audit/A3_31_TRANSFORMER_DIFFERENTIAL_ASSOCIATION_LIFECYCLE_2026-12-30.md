# A3.31 — Persisted transformer differential association lifecycle
Date: 2026-12-30
Canonical baseline: PR #2022 head `5808904799053657ee3efe8880225080721169be`.

## Implemented
- Added immutable, schema-v1 `TransformerDifferentialAssociationLifecycle` evidence with monotonically increasing revision, ACTIVE/INVALIDATED state, explicit invalidation reason and SHA-256 fingerprint of the captured association snapshot.
- Captured exact binding/scheme, transformer and CT identities/incarnations, winding side and terminal role, CT P1/P2 side and polarity, CT primary topology fingerprint, phase/sequence and both CT nameplate current ratings.
- Added immutable binding helpers to persist/restore the current lifecycle record, retain superseded records in history and explicitly invalidate an active record.
- Added Application service entry points to record a new active lifecycle revision, reconcile it against live equipment/binding state and persist explicit invalidation when evidence is stale, and to explicitly invalidate a record with an engineer-supplied reason.
- Recording requires the active differential scheme to contain the binding and protect the exact transformer; live transformer/CT identity, incarnation, service state, polarity, ratings, binding ratio, terminal role, CT side/fingerprint and phase membership must agree.

## Lifecycle rules
- Revisions are immutable. Superseding evidence creates a new active revision; it does not overwrite historical evidence.
- Equipment replacement, CT replacement, changed nameplate ratings/polarity, changed terminal role, changed CT primary-side binding/fingerprint, changed phase membership or out-of-service equipment causes reconciliation to invalidate the current active record.
- An invalidated record cannot be silently reactivated; a new verified record must be supplied as a later revision.
- The service changes Protection project binding metadata only. It does not mutate Core equipment, topology, commissioning evidence or relay state.

## Boundaries / dependency
- This lifecycle layer does not implement or enable transformer ANSI 87T compensation, vector-group phase correction, zero-sequence treatment, inrush/overexcitation supervision, CT saturation supervision or trip behavior.
- Full winding-to-CT association resolution remains the A3.30 contribution in PR #2132 and must be reconciled onto this canonical baseline before the two contributions are treated as an integrated feature.
- No association is inferred from equipment names, ordering or proximity.

## Verification
Source fetch-back only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI or numerical checks were run.
