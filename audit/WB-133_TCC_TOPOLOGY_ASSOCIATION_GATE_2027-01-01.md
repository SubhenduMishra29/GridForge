# WB-133 — Topology-aware Protection/TCC association gate

Date: 2027-01-01

## Canonical integration disposition

Madhuri's original draft PR #2248 was based on an earlier #2022 head. Its code change was reconciled onto the latest `balance/engineering-workbench-continuation-2026-12-25` branch rather than merging the stale-base PR.

The canonical Application TCC association gate now requires an exact current-measurement binding for the selected Protection element, resolves source equipment and endpoint identity against the active Network, and reuses the existing Protection CT P1/P2 topology fingerprint and commissioning-evidence validator. Diagnostics are filtered to the selected binding/element identity.

During review, a misplaced duplicate ANSI 64REF validation block was found at the start of `validate_measurement_binding_associations`; it referenced locals not defined in that method. The duplicate block was removed; the separate owning 64REF validation path was retained.

## Deliberate boundaries

- No parallel topology registry, connectivity graph, inferred protected-object mapping or synthetic CT/relay relationship was introduced.
- The gate validates the live current-measurement/CT topology and existing explicit Protection action target. It does not invent feeder-direction or protection-zone semantics.
- Family-specific provider/editor coverage and complete physical protection-zone reachability remain separate work.

## Verification

Source fetch-back and static inspection only. Tests, imports, compilation, CI, startup, runtime, GUI, accessibility, numerical and engineering acceptance remain pending.
