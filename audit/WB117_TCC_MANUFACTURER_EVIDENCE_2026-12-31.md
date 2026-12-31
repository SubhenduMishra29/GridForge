# WB-117 — TCC provider lifecycle and traceable source evidence

Date: 2026-12-31

## Refreshed baseline
- Re-fetched authoritative PR #2022 immediately before implementation and final comparison.
- Current continuation head: `665dac69e0660134f321cb90d1e17ff902d178b1`.
- PR #2220 was based on the earlier `8eb6c9d...` head. This branch carries its registry implementation forward onto the refreshed #2022 baseline instead of asking the continuation branch to accept a stale-base dependency.
- Final compare is 7 commits ahead, 0 behind.

## Implementation
- Carried forward the Application-owned `TCCProviderRegistry` from WB-116: explicit plugin registration, deterministic discovery, fail-closed ambiguous-family resolution, descriptor/instance validation, result provenance validation, and owner-checked unregister.
- Composed the registry into the refreshed Application facade and exported its public API.
- Added immutable `TCCSourceEvidence` to the Core TCC provider contract. Each record captures evidence identity, manufacturer, equipment model, document title/revision, page reference, curve reference and optional HTTP(S) source URI.
- Extended `TCCCharacteristicResult` with detailed source evidence while preserving existing `source_evidence_ids` compatibility. Detailed evidence identities are checked for uniqueness and consistency.
- Exported the evidence contract through `core.protection`.
- Added tests for evidence provenance, document/curve references, URI validation, duplicate identity, compatibility and registry lifecycle.

## Engineering boundaries
- No manufacturer curves, trip-unit settings, fuse data or device operating bands have been invented. Evidence records are a traceability contract, not proof of authenticity or commissioning acceptance.
- Actual provider implementations must populate evidence from verified manufacturer publications or applicable standard sources. Provider-specific physics remains plugin-owned.
- The current UI's ANSI 51/51N provider/read-model adapter and existing coordination engine remain the presentation/grading authorities. Full registry-to-UI provider selection, manufacturer tolerance-band visualization and SLD↔TCC synchronization remain open.
- No duplicate grading, CT scaling, curve interpolation or breaker clearing-time inference was introduced.

## Verification
- Changed source and tests were fetched back from the fork.
- Final comparison: 7 commits ahead, 0 behind the refreshed #2022 continuation head.
- Tests, import checks, compilation, lint/type checks, CI, numerical acceptance, runtime and GUI checks were not run. No passing status or engineering acceptance is claimed.
