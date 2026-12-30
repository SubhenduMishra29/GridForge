# A3.36 — Typed transformer ANSI 87T compensation and supervision evidence contract

Date: 2026-12-30
Reconciliation base: canonical #2022 head `adc2f5a00cbcdf1a5ee6a173957d3de0a4f24505`.

## Source findings

The current canonical base contains the generic differential scheme configuration and its generic phase-compensation field, but it does not contain the A3.36 transformer-specific evidence contract. The generic field is not sufficient to establish a transformer compensation convention or its provenance.

## Implementation

Added `core/protection/transformer_differential_adapter_contract.py` with immutable schema-v1 evidence types.

The compensation convention explicitly records transformer identity/incarnation, HV/LV winding order, phase sequence, primary-ampere basis, zone-positive direction, CT polarity treatment, phase-shift sign convention, ratio-normalization convention, zero-sequence treatment, and source evidence references.

Exactly one supervision evidence record is required for each of inrush, overexcitation and CT saturation. CONFIGURED requires a settings-profile reference, vendor-document reference and profile revision. NOT_APPLICABLE_APPROVED requires approval evidence and rationale. REQUIRED_MISSING and UNQUALIFIED do not count as complete evidence.

## Safety boundary

`evidence_complete` reports evidence completeness only. It does not establish commissioning acceptance, numerical adapter validity, execution readiness or permission to evaluate differential current. No compensation matrix, clock-to-relay sign, ratio correction, zero-sequence behavior, vendor threshold, trip or breaker action is inferred or implemented. The transformer ANSI 87 fail-closed boundary remains unchanged.

## Integration boundary

This is a selective source prerequisite on the refreshed #2022 base. It does not yet persist the contract in ProtectionProjectConfiguration or integrate A3.37 lifecycle records. Those require a separate transactionally owned Application change.

## Verification

Source fetch-back only. No tests, imports, compilation, CI, runtime, GUI, persistence round-trip or numerical checks were performed.
