# WB-140 — family-aware TCC integration and TCC↔SLD navigation

Date: 2027-01-02

## Baseline and reconciliation

- Authoritative continuation baseline: PR #2022, refreshed head `57a51fa7c53c963b30cbfcba26288eaae32d4db4`.
- The source for PR #2260 was based on older #2022 head `5a98e2c94ab8184b92313516c00acab7d92f99a7`. Its UI file had not changed on the intervening #2022 updates; the unique family-routing hunk was therefore selectively carried forward rather than merging the stale branch or its full history.
- Combined branch: `protection/wb139-tcc-sld-selection-sync-20270102-r1`.
- This branch retains WB-139 exact TCC→SLD navigation and adds the unique WB-115/WB-124 family-aware routing UI. The existing canonical #2022 source is not modified.

## Implemented in combined source

- Added an exact equipment-family selector for the currently selected Protection function.
- Relay identity remains available. Breaker and Trip Unit are exposed only for explicit Breaker action-target + trip/open; Fuse only for explicit Fuse target + trip/open/blow; Motor Protection only for explicit Motor target + stop/trip.
- Configuration discovery and draft creation are filtered by exact active project, equipment ID, device family and Protection-element ID.
- Reuses the existing TCC provider registry, provider-declared input contracts, schema-driven dialog, Application command lifecycle and commissioning association validator. No second provider registry or configuration authority is introduced.
- Recloser and Transformer Protection remain unavailable/fail-closed because exact canonical action-target and provider/engineering contracts are not established.
- WB-139's explicit TCC→SLD selection action is retained in the same panel and uses the shared SelectionManager. Existing SLD→TCC resolution is preserved.

## Provider-selection boundary

- The existing TCC provider selector selects providers for the relay characteristic projection and filters descriptors to available providers declaring `OVERCURRENT_RELAY` support.
- Device-family draft configuration uses the same registry's declared family-specific input schemas and provider contracts.
- This increment does not claim that breaker, fuse, motor, recloser or transformer device-family characteristic curves are plotted by the relay characteristic path. Provider execution remains fail-closed on unsupported family/request combinations.

## Preserved parallel contributions

- PR #2260 remains open pending formal review/supersession; its unique source has been selectively incorporated, not wholesale merged.
- PRs #2264 and #2265 remain separate Protection contributions. Re-fetch and reconcile them against the latest #2022 head before any further integration.
- No contribution was merged into canonical #2022 or root `main`.

## Verification boundary

Source fetch-back and commit comparison only. No tests, imports, compilation, lint/type checks, CI/workflows, startup, runtime, GUI, save/reopen, numerical or engineering acceptance checks were run. Active-workspace, project-switch, multi-document, commissioning and engineer-journey acceptance remain pending.
