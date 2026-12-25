# SLD-14/15 — CT primary orientation and rollback-compensation matrix

Date: 2026-12-25
Baseline: user-designated PR #2022 continuation head `fc0d9536c123018fe2bf64e1c93e280bee4ceaa1`; current source reconciliation performed against `balance/engineering-workbench-continuation-2026-12-25`.

## CT orientation contract

The selected Simple Wire endpoint order is authoritative: endpoint A maps to the inserted CT input-side primary terminal and endpoint B maps to its output-side primary terminal. At an existing CT primary terminal, the inserted CT must present the opposite primary role.

| Existing CT terminal | Selected endpoint | Inserted CT terminal | Effective mapping (A, B) |
|---|---|---|---|
| P1 | A | P2 | (P2, P1) |
| P2 | A | P1 | (P1, P2) |
| P1 | B | P2 | (P1, P2) |
| P2 | B | P1 | (P2, P1) |

For a lead bounded by two CTs, complementary P1/P2 and P2/P1 pairs are accepted. Equal-polarity P1/P1 and P2/P2 pairs are rejected during preflight with INSERTION_CT_PRIMARY_ORIENTATION_CONFLICT, before Core child commands mutate Network. Non-CT mappings remain unchanged. PT/CVT shunt boundaries and CT secondary terminals remain outside this series-insertion contract.

## Rollback-compensation contract

The SLD insertion inverse attempts both replacement-wire removals, inserted-node restoration/removal, and original-connection restoration independently. A failure in one inverse does not skip the others. Original exception objects are retained in BaseExceptionGroup; CommandManager marks the transaction boundary degraded, while process-level interruptions retain interruption semantics.

## Verification boundary

Implementation and register reconciliation only. Regression cases were authored in contributor PR #2009 but are not integrated or executed under the current tests-later/source-only restriction. No tests, imports, compilation, CI/workflows, startup, runtime, GUI or numerical checks were run. Full engineer journey, recovery UI, durable unsaved recovery-artifact policy, undo/redo and save/reopen acceptance remain open. Do not mark SLD-14/15 functionally accepted.


## Current source reconciliation — CT primary conductor projection (2026-12-25)

The canonical source now contains the following source-level contracts, beyond the orientation mapping above:

- `ElectricalInsertionService._resolve_series_ct_targets()` admits only CT P1/P2 as stackable instrument endpoints, rejects PT/CVT primary endpoints from series insertion, and accepts a target CT primary terminal only when it is unbound or attached to a canonical Bus that the insertion transaction can release.
- `_resolve_ct_insertion_terminal_mapping()` applies the four-row orientation matrix before creating the inserted Core equipment. Equal-polarity CT-to-CT lead boundaries fail closed with `INSERTION_CT_PRIMARY_ORIENTATION_CONFLICT`.
- `build_phase_domain_conductor_network_from_sld()` materializes distinct CT P1/P2 equipment-terminal nodes and one deterministic `INTERMEDIATE_CONDUCTOR` primary segment per CT, joined by two explicit `CONTINUITY` incidences. Each Simple Wire receives its own intermediate segment and endpoint incidences; the CT segment is not conflated with either wire segment.
- PT/CVT primary terminals are materialized as independent shunt terminal nodes with no implicit continuity between them. Phase-to-earth PT/CVT arrangement remains deliberately disabled until a dedicated earth-domain endpoint contract exists.

**Disposition:** SLD-14 has a source-level intermediate-conductor projection; the older register phrase “current guard remains until implemented” is stale and must not be used as a statement that no intermediate conductor model exists. SLD-14/15 remain open for integrated insertion/projection lifecycle, failure compensation, deletion, undo/redo, persistence and acceptance. The four-row orientation algorithm is source-present; no tests were run and no functional acceptance is claimed.

Source paths inspected: `core/application/services/electrical_insertion_service.py`, `core/network/phase_domain_conductor_network.py`, `core/network/topology_snapshot.py`, and `core/network/network.py`. Source fetch-back only; no tests/imports/compilation/lint/CI/workflows/startup/runtime/GUI/numerical checks.
