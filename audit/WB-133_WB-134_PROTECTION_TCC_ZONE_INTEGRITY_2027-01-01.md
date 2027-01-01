# WB-133/WB-134/WB-135 — Protection/TCC and Protection Zone integrity

Date: 2027-01-01

## Canonical reconciliation

Madhuri PR #2249 was based on refreshed #2022 head `eede714424a25b6efdbda8e016ece43d08f904c6`. The source changes were reconciled into the canonical continuation branch `balance/engineering-workbench-continuation-2026-12-25`, preserving the branch's intervening WB-133 corrections and the original fork contribution history.

## WB-133 — TCC measurement topology gate

- Require an exact current-measurement binding owned by the selected TCC Protection element.
- Resolve source equipment and endpoint identity against the active Core Network.
- Reuse `ProtectionConfigurationService.validate_measurement_binding_associations()` for CT P1/P2 topology fingerprint and commissioning-evidence validation.
- Scope diagnostics to the selected binding/Protection element and fail closed.
- Preserve exact action-target checks and unsupported transformer/recloser safeguards.
- Remove the misplaced duplicate ANSI 64REF block from the CT topology validator; retain the correctly scoped 64REF validation path.

## WB-134 — Protection Zone commissioning integrity

- Require the zone's recorded topology revision to match the current, rebuilt and valid Core Network topology.
- Require exact relay membership for member Protection functions.
- Require every member function to have an explicit supported breaker trip/open action mapping.
- Require exact equality between the zone trip-target set and the member functions' action-target set.
- Require current-measurement boundary bindings owned by member Protection elements and revalidate each binding's live CT topology/commissioning evidence through the canonical Protection service.

## WB-135 — Explicit endpoint component association

- Resolve protected-object Bus attachment or equipment-terminal components through the canonical ConnectivityResolver.
- Include direct terminal-to-Bus attachments in the component mapping by matching their Bus identity to registered Bus-attachment topology vertices.
- Resolve Branch-derived Line/Cable equipment terminal types using the same concrete-class fallback as the canonical Core topology builder.
- Require each member Protection function to have at least one current-measurement boundary binding.
- Require each binding's selected CT primary-side endpoint component and each declared breaker terminal component to intersect the protected object's explicit topology component.
- Fail closed when endpoints are absent, disconnected, stale or cannot be resolved.

## Deliberate limits

This is component-level physical association, not proof of directional feeder reachability, breaker interrupting duty, protection-zone selectivity or time-current grading. Those require explicit canonical terminal/zone semantics and separate engineering acceptance. No parallel topology graph, inferred equipment adjacency or display-name matching is introduced.

## Verification

Source fetch-back and static inspection only. No tests, imports, compilation, CI, startup, runtime, GUI, accessibility, numerical or engineering acceptance checks were run.
