# TCC integration correction tranche — 2027-01-01

## Applied source corrections

- Exposed `TCCCalculationApplicationService` from the canonical bootstrap composition root, using the existing Application-owned TCC provider registry, active project scope, canonical Core/Protection association validator and breaker-timing evidence service.
- Made manufacturer/model/catalogue revision a strict optional all-or-none identity tuple in persisted TCC device configuration. Generic standards-based characteristics retain an exact characteristic ID without fabricated catalogue metadata.
- Expanded immutable `TCCRequestIdentity` to include the exact requested characteristic ID and optional manufacturer/model/catalogue revision tuple. Provider result construction and registry comparison now bind the full request identity; result characteristic mismatch is rejected.
- Made provider source-evidence manufacturer/model comparison conditional on a catalogue-backed configuration; generic source evidence is not forced into invented manufacturer metadata.
- Removed silent empty TCC aggregate creation from project save. Missing snapshots now fail closed; the explicit 13→14 migration remains the legacy upgrade path.

## Preserved boundaries

- Commissioning still requires per-input linked evidence and exact source-kind equality.
- Prepared/Verified/Approved assignments remain governed by the trusted organisational authorization provider; same-person assignments are not hard-coded out.
- Transformer-protection and recloser associations remain fail-closed until canonical Core target contracts exist.
- Physical topology reachability remains unproven and is not claimed.
- TCC remains in the existing Protection workbench and uses the existing Application command, provider and coordination authorities.

## Verification

Source changes and register entries only. No tests, imports, compilation, lint/type checks, CI, startup/runtime, GUI, numerical checks or engineering acceptance were run.
