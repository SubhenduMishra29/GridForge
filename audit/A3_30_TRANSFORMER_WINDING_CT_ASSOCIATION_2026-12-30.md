# A3.30 — Transformer Winding-to-CT Association
Date: 2026-12-30
Baseline: canonical PR #2022 head `6bceaa0159d5a47274ac3aebbbfb195e3a5067ab`.

## Implemented
- Added `TransformerDifferentialCTAssociation`, an immutable resolved association record.
- Added `resolve_transformer_differential_ct_associations` in Core Protection.
- Added `ProtectionConfigurationService.resolve_transformer_differential_ct_associations(scheme_id)` to resolve the authoritative Transformer and CT objects from the active Core Network and the scheme's explicit binding IDs.

## Association evidence required
Each differential binding must explicitly provide:
- protected Transformer identity and exact transformer terminal endpoint;
- HV or LV side matching the Transformer's declared winding terminal role;
- versioned `transformer_differential_association` metadata with exact Transformer and CT equipment incarnation IDs, winding side and CT primary side;
- explicit CT P1/P2 primary-side association and existing topology fingerprint;
- live CurrentTransformer identity, in-service state, nameplate ratio matching the persisted binding ratio and physical CT polarity;
- explicit phase/sequence membership and explicit scheme current direction.

The resolver rejects legacy-unqualified equipment, stale incarnation references, missing evidence, wrong equipment/terminal type, ratio mismatch, out-of-service CTs, duplicate CT membership, duplicate phase membership, and unequal HV/LV phase membership. It does not infer a winding, CT side, polarity, ratio, phase or direction.

## Scope boundary
This contribution resolves the equipment association contract only. It does not calculate transformer ratio/phase compensation, zero-sequence treatment, inrush/overexcitation restraint, CT saturation supervision or trip behavior. It does not enable ANSI 87T evaluation. The existing generic differential kernel must remain blocked for transformer schemes until the dedicated adapter is complete and the separate A3.28 fail-closed contribution is reconciled.

## Existing topology validation
The resolver requires the binding's persisted CT primary-side fingerprint. Live fingerprint recomputation remains owned by the existing `ProtectionConfigurationService.validate_measurement_binding_associations(network)` topology validator; the resolver does not duplicate the topology algorithm.

## Verification
Source fetch-back only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI or numerical checks were run.
