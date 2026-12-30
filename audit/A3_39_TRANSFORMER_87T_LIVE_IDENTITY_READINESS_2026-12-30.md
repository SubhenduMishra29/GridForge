
# A3.39 — Read-only live transformer identity readiness projection

Date: 2026-12-30
Implementation base inherited from A3.38: `2f81ac86451d7f602b2a70c921c44a3f771bb971`. Canonical #2022 has since advanced to `cc282a551e52ea54260f6de6cd88481a503153f1`; this branch has not yet been reconciled to that newer base.

## Implementation

- Added `ProtectionConfigurationService.project_transformer_differential_adapter_evidence_readiness()` as a read-only projection over the persisted A3.38 scheme metadata and the authoritative Core Network.
- Resolves the scheme's protected object using `Network.get_by_identity()` and requires an actual Core `Transformer` instance.
- Compares the live Transformer's immutable `id` and `equipment_incarnation_id` with the persisted typed contract/lifecycle via the existing persistence projection.
- Missing Network or missing live incarnation is never accepted as identity proof. A legacy Transformer with `equipment_incarnation_id=None` is UNQUALIFIED.
- Preserves INVALIDATED and fingerprint-mismatch states before attempting live identity resolution.
- Does not compare the aggregate Protection revision to the evidence revision: unrelated project changes must not stale this scheme. Scheme edits are expected to invalidate evidence through the existing owning update route.
- The result is evidence readiness only; it does not enable ANSI 87T, calculate compensation, evaluate protection, authorize trips or operate breakers.

## Known boundary

The current Protection aggregate does not expose an independent per-scheme revision token. This projection therefore relies on the existing scheme-update lifecycle invalidation route to identify scheme edits and deliberately avoids treating unrelated aggregate revisions as scheme changes. A future independent scheme revision authority would strengthen detection of out-of-band mutation.

## Verification

Source-only fetch-back and Git comparison. No tests, imports, compilation, CI, runtime, GUI, persistence round-trip, numerical checks or protection execution were performed. This branch remains five commits behind the refreshed canonical #2022 base and requires selective reconciliation before contribution.
