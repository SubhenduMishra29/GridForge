# WB-119 — plugin-owned manufacturer TCC family providers

Date: 2027-01-01

## Baseline reconciliation
- Re-fetched the authoritative #2022 continuation branch at head b035007045f4e63f56934d184a832911bb158562 before implementation.
- Confirmed the refreshed baseline already contains WB-118's immutable manufacturer catalogue, detailed TCC source-evidence contract, Application provider registry and public Protection exports. No stale WB-118 source was copied or duplicated.
- Created the WB-119 branch directly from the refreshed #2022 head. This avoids the earlier WB-118 branch's 98-commit behind state.

## Implemented
- Extended TCCCharacteristicRequest with optional, all-or-none exact manufacturer, equipment model, characteristic and catalogue revision identity while preserving existing positional request compatibility.
- Added a plugin-side one-family ManufacturerCatalogueTCCProvider adapter. It resolves only exact catalogue keys and returns the catalogue's original characteristic points, operating bands and source evidence unchanged.
- Added provider contract tests for exact resolution, family/model mismatch, incomplete identity, source URI validation and all seven declared device families.
- Reused the existing Application-owned TCCProviderRegistry for explicit plugin registration and provider discovery; no second registry or Core-owned plugin lifecycle was introduced.

## Boundaries and remaining work
- No manufacturer curve values, device ratings, protection settings, trip times or tolerance values were invented. Test records are synthetic fixtures only.
- No curve interpolation, equation fitting, CT scaling, breaker clearing-time inference or Protection Study grading logic was introduced.
- Provider catalogue profiles still need to be supplied by real plugin packages from verified manufacturer/standards publications; the adapter does not authenticate source documents.
- Registry-driven UI provider selection, SLD↔TCC canonical equipment/function selection synchronization, visible manufacturer tolerance envelopes and end-to-end multi-device coordination UI remain unimplemented in this batch.

## Verification
- Changed files were fetched back from GitHub after writes.
- No tests, imports, compilation, lint/type checks, CI, numerical acceptance, runtime or GUI checks were run. No passing status or engineering acceptance is claimed.