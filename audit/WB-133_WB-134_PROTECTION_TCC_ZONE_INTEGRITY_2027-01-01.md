# WB-133/WB-134 — Protection/TCC and Protection Zone integrity

Date: 2027-01-01

## Baseline and contribution

- Refreshed authoritative #2022 continuation head: `eede714424a25b6efdbda8e016ece43d08f904c6`.
- Dedicated Madhuri fork branch: `protection/wb133-wb134-zone-integrity-2027-01-01`.
- This branch reapplies WB-133 against the refreshed baseline and adds WB-134. It does not target root `main`.

## WB-133 — TCC measurement topology gate

- Require an exact current-measurement binding owned by the TCC Protection element.
- Resolve its source equipment through the active Core Network.
- Reuse `ProtectionConfigurationService.validate_measurement_binding_associations()` to verify CT P1/P2 component fingerprint and commissioning evidence.
- Scope diagnostics to the selected binding/Protection element and fail closed.
- Preserve explicit action-target checks and unsupported transformer/recloser safeguards.

## WB-134 — Protection Zone commissioning integrity

- Require a commissioned zone's recorded topology revision to equal the active Core Network topology revision.
- Require every member Protection function to have an explicit supported breaker trip/open action mapping.
- Require the zone's trip-target set to exactly equal the member functions' action-target set.
- Require current-measurement boundary bindings and revalidate each exact binding's live CT topology/commissioning evidence using the existing Protection configuration service.
- Fail closed with stable domain error codes for stale topology, incomplete action mapping, mismatched trip targets and invalid measurement associations.
- Preserve draft-zone authoring and the existing project aggregate's exact membership validation.

## Deliberate limits

- No parallel topology graph or inferred feeder/protection-zone reachability was introduced.
- This tranche proves topology revision freshness, explicit action-target membership and CT measurement qualification. It does not claim electrical reachability from protected object through all breakers or selective grading; those require a canonical protection-zone graph/terminal contract and separate acceptance.

## Verification

Source fetch-back/static inspection only. No tests, imports, compilation, CI, startup, runtime, GUI, accessibility or numerical checks were run.


## WB-135 — Explicit Protection Zone endpoint reachability

- Resolve the protected object's explicit electrical endpoint components from the canonical Core connectivity graph.
- For Bus targets, use only registered Bus attachment vertices; for terminal-owning equipment, use exact owner/type/terminal-role identities.
- Require every member Protection function to own at least one current-measurement boundary binding.
- Require each binding's selected CT primary-side endpoint component to intersect the declared protected object's component.
- Require every declared breaker trip target to have at least one explicit terminal component intersecting the protected object's component.
- Fail closed when endpoints are absent, disconnected, stale or cannot be resolved; no inferred adjacency or equipment-name matching is accepted.
- This establishes component-level physical association only. It does not prove directional feeder reachability, interrupting duty, zone selectivity or time-current grading; those remain separate engineering acceptance requirements.
