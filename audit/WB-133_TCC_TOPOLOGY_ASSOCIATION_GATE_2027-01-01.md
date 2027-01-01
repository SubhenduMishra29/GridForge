# WB-133 — Topology-aware Protection/TCC association gate

Date: 2027-01-01

## Baseline and scope

- Authoritative continuation baseline: PR #2022 head `8569516179b93ad292aa5f75092d5c41847c92ed`.
- Implementation branch: `protection/tcc-topology-association-gate-2027-01-01` in `madhuri196mishra-cpu/GridForge`.
- This change is a dependent draft contribution; it does not target or modify root `main`.
- FBD work remains paused.

## Gap closed

The commissioned-only TCC calculation gate already checked exact project, Protection element, relay, equipment identity/type and Protection action-target mapping. It did not require a live current-measurement binding for the Protection function or revalidate that binding's commissioned CT primary-side association against the active Core Network topology.

## Implementation

- Require at least one exact current-measurement binding owned by the selected Protection element before a TCC configuration can pass the Application association gate.
- Resolve each binding's exact `source_equipment_id` through the active canonical Network; no display-name or read-model matching.
- Reuse `ProtectionConfigurationService.validate_measurement_binding_associations()` as the single topology/evidence authority. This rechecks the persisted CT P1/P2 component fingerprint and commissioning evidence against live topology.
- Scope returned diagnostics to the exact binding and Protection-element identities being evaluated, so unrelated Protection functions do not block this TCC association.
- Fail closed on missing bindings, unresolved source identities, stale topology/commissioning evidence or validation exceptions.
- Preserve existing exact relay/action-target type checks and existing unsupported transformer/recloser fail-closed behavior.

## Deliberate boundaries

- No new topology registry, duplicate connectivity graph, inferred protected-object mapping or synthetic CT/relay relationship was introduced.
- This gate proves the current measurement binding's live source/CT topology and the existing explicit Protection action target. It does not invent a feeder-direction or protection-zone relationship where the project has not explicitly modelled one.
- Device-family provider/editor coverage, full SLD↔Protection↔TCC interaction, persistence acceptance and runtime/numerical/engineering acceptance remain separate tasks.

## Verification

Source fetch-back and static inspection only. No tests, imports, compilation, CI, startup, runtime, GUI, accessibility or numerical checks were run.
