# WB-125 — Protection TCC request identity integration — 2027-01-01

## Baseline and reconciliation

- Implementation is stacked on the reconciled TCC contract/provenance branch at `d3399d6340f5eec542935f1f7a84d2c2cc416eae` (PR #2234).
- The Protection TCC UI source was selectively taken from the latest #2225 UI contribution, not by merging the PR branch wholesale.
- #2225 already provides atomic cross-domain SLD/Protection selection and provider-supplied tolerance-envelope rendering; those implementations were preserved.

## Implemented

- Relay-provider requests now include a deterministic exact characteristic identity in `STANDARD:FAMILY` form, derived from the configured curve standard and curve family.
- Requests retain exact relay identity, project ID, activation-scoped configuration fingerprint, typed pickup/time-dial inputs and textual Protection function/ANSI/curve attributes.
- Provider execution continues through the Application-owned registry. The strict registry rejects missing characteristic identity, provider/version mismatch, a result that does not echo the exact `TCCRequestIdentity`, or a returned characteristic identity that differs from the requested identity.
- SLD↔TCC selection continues to use the atomic SelectionManager cross-domain operations from #2225; different SLD equipment and Protection relay identities require an explicit association.
- Existing provider operating-band envelopes remain sourced only from validated provider results. No synthetic curve or tolerance data is added.

## Boundaries / remaining work

- This is the strict relay-provider request migration only. It does not claim that every external plugin provider has migrated to echo `request.identity` and return the exact requested characteristic ID; nonconforming providers are intentionally refused by the registry.
- The relay UI still uses canonical IEC/IEEE Protection settings as its input source. Family-specific breaker, fuse, trip-unit, recloser, motor and transformer editors still need to bind exact equipment identities to provider-declared scalar/text schemas and commissioned configuration records.
- Commissioned-only calculation remains owned by the Application TCC calculation service. Draft or uncommissioned inputs must not be used to produce Study curves.
- General equipment-to-Protection association remains fail-closed where the Core/action-target contract cannot prove the relationship.
- Tests, imports, compilation, lint/type checks, CI, runtime, GUI and numerical engineering acceptance were not run.

## Status

Source change committed and audit/register updates recorded. Review and acceptance remain pending.

- Provider result validation now checks exact echoed manufacturer/model/characteristic/catalogue revision in addition to device/project/family/configuration revision. Generic non-catalogue requests must echo the catalogue tuple as absent. This selectively integrates the complementary #2235 provenance correction.
