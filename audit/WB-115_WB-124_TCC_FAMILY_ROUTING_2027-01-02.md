# WB-115/WB-124 — family-aware TCC device configuration routing

Date: 2027-01-02

## Baseline and contribution

- Re-fetched canonical PR #2022 immediately before implementation.
- Exact #2022 head used: `5a98e2c94ab8184b92313516c00acab7d92f99a7`.
- Dedicated Madhuri branch: `tcc/family-aware-device-configuration-routing-20270102`.
- Target continuation branch: `balance/engineering-workbench-continuation-2026-12-25`.
- PR #2022 remains open/Draft; no changes were made to canonical main or the continuation branch.

## Existing authorities reused

- `ProtectionFunctionConfiguration` already carries exact relay identity and optional action-target type, ID and action.
- The Application bootstrap commissioning validator independently resolves exact Core Relay/Breaker/Fuse/Motor identities and validates the selected Protection function's current-measurement/CT topology.
- `TCCDeviceConfigurationService`, immutable Application commands, provider registry, family-specific provider input contracts and the schema-driven draft dialog remain the only configuration lifecycle/provider authorities.

## Implemented

- Added a family/equipment selector to the Protection TCC panel.
- Always expose the exact associated overcurrent-relay identity.
- Expose Breaker and Trip Unit only when the selected Protection function has an explicit Breaker action target with trip/open action.
- Expose Fuse only for an explicit Fuse target with trip/open/blow action.
- Expose Motor Protection only for an explicit Motor target with stop/trip action.
- Route draft creation and configuration discovery through the selected exact equipment ID, TCC family and Protection element ID.
- Preserve exact project scoping and existing draft/commission/revoke command lifecycle.
- Keep Recloser and Transformer Protection unavailable because no exact canonical Core action-target association exists.

## Verification boundary

Source fetch-back only. No tests, imports, compilation, lint/type checks, CI/workflows, startup, runtime, GUI, save/reopen, numerical or engineering acceptance checks were run.
