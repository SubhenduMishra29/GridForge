# Madhuri Contribution Reconciliation — 2026-12-29

## Scope and integration target

Repository: `SubhenduMishra29/GridForge`  
Target branch: `balance/engineering-workbench-continuation-2026-12-25`  
Observed branch HEAD before this reconciliation: `76ef58c9c1b6fa32867e077da448ab93ae77c789`.

This is a source-level reconciliation of the inspected Madhuri contribution set. It is not a blanket merge of the Madhuri fork or a claim that every historical PR has been fully audited. Closed status is not treated as proof of integration. No PR was merged or closed as part of this work.

## Verified contribution dispositions

### PR #2089 — PRO-04 Protection Zone authoring

- PR state: closed, unmerged draft; branch was based on canonical #2022 head `6c4744fd6dca53c063c8ac3bddad474d69ab0821`.
- The contribution's `ui/protection/protection_zone_panel.py` exists on the target branch as a later revision (fork blob `c53128f91e876ece43f5f1a3e072a8d258d67eed`; target blob `a09b0c296658c56802b8d00eb6c9c14a9c031b6b`). The target revision adds explicit `dispose()` cleanup, clears project-scoped state and releases the Application reference.
- `ui/protection/protection_workspace.py` on the target imports and constructs `ProtectionZonePanel`; the target workspace is newer than the PR branch and uses the shared `EngineeringCanvasView` path.
- Disposition: feature source is present and advanced on target; do not cherry-pick the older panel/workspace.

### PR #2066 — FBD lexical resolution and typed expression primitives

- PR state: closed, unmerged draft; source branch was based on canonical #2022 head `437ef2b773ea8c48d3799fb2d4de31e4a73035e9`.
- `core/control/fbd_expression.py` exists on target as a later implementation (fork blob `5360075a3efcf3a292ad855bdafbdc8af6cc4242`; target blob `fa898026adc025a8b0f13f20e970ba423c570e93`). Target adds explicit expression length/token/depth/evaluation bounds, integer range constraints and `FBDExpressionBinding` integration.
- `core/control/fbd.py` is also more advanced on target: schema v2 and persisted expression-binding model are present beyond the PR's schema-v1 expression primitives.
- Disposition: retain target implementation; do not cherry-pick older parser or FBD model files. Expression execution integration and broader IEC semantics remain distinct follow-up work, not inferred complete by this reconciliation.

### PR #2041 — SLD-18 atomic local-earth lifecycle

- PR state: closed, unmerged draft; source branch was based on canonical #2022 head `2d40e8adba5748369889bfa2a978108b5bedb5a4`.
- The following source files are byte-identical by blob SHA between the PR branch and current target:
  - `core/application/commands/phase_domain_conductor_commands.py`: `2d0fa3e7b95e71cac46eec68edb6e7b6bebe2734`
  - `core/application/services/phase_domain_conductor_service.py`: `2815fe9e307fee7c7dbca644618a92999bc5852c`
  - `core/network/network.py`: `aa59e344c1f1ef0e960357b5a789887f2a7f9869`
- Disposition: implementation is already present exactly; no patch required. This does not itself close all PT/CVT primary-earth endpoint or engineering acceptance gaps.

### PR #2010 — recovery artifact integrity and SH-12 lifecycle callback ownership

- PR state: closed, unmerged draft; branch is based on a historical #1696-derived tree and changes 351 files. Wholesale integration is unsafe.
- `core/application/recovery.py` is byte-identical between PR branch and target: `6d7fbfac8dae88bfbaa6121094528ba222e847f2`. It contains v2 checksum inspection and explicit v1 `LEGACY_UNVERIFIED` classification.
- `core/application/command_manager.py` on target retains v2 snapshot/envelope SHA-256 generation and is a later revision than the PR branch.
- `core/application/recovery_artifacts.py`, `ui/dialogs/recovery_artifact_manager.py` and `core/application/project_lifecycle.py` are later target revisions. The target lifecycle has owner-scoped activation callback registration/teardown and additional project lifecycle ownership; the recovery manager also uses an expected-path retention preview guard.
- Disposition: the stated recovery/SH-12 foundations are present in evolved form; do not cherry-pick the 351-file historical branch. Other files in that historical PR were not exhaustively reconciled by this pass.

### PR #1968 — SLD-14/15 stacked CT insertion and conductor identity

- PR state: closed, unmerged draft; branch is a large historical tree (323 changed files) with substantial divergence from the current target.
- `core/network/phase_domain_conductor_network.py` is byte-identical between branch and target: `fb84a74972f7a8f08bf4459dcdbe92fb50936a9b`.
- `core/application/ct_commissioning.py` is byte-identical: `cac9081b8f3affe34f096c1872d27a6b4c1647ea`.
- Target `core/application/services/electrical_insertion_service.py` and `core/application/services/sld_service.py` are later revisions with additional CT orientation, typed endpoint/binding, insertion rollback and SLD binding-generation work. The old branch-only snippets are not to be transplanted without method-level reconciliation.
- Disposition: preserve target's evolved source and do not cherry-pick the historical 323-file branch. Remaining SLD-14/15 lifecycle, rollback, save/reopen and engineer acceptance items stay open where recorded in the task register.

## Other already established dispositions

- PR #2035 (SLD-18 grounding/earth-neutral topology contract) is merged.
- PR #2052 (Application-owned FBD layout command) is merged.
- PR #2090 (drawing-first SLD first screen) is merged.
- PR #2123 (engineer-confirmed legacy SLD recommission) is merged.
- The SH-11 PR family #2092–#2122 was previously source-reconciled against the target; intermediate/replacement drafts are not to be replayed independently. The relevant target files were fetched and contained the corresponding mode, rendering, annotation, reconnect, symbol-transform and live-zoom paths.

## Explicit exclusions and remaining work

- Do not merge the Madhuri fork's `main` wholesale; its history is substantially divergent from the target.
- Do not cherry-pick PR #1968 or #2010 wholesale. Their historical branches carry hundreds of files and unrelated changes.
- This pass is limited to the PRs and source paths listed above. Older Madhuri PRs and the remainder of the large historical branches still require contribution-by-contribution inventory before the whole Madhuri contribution set can be marked reconciled.
- No tests, imports, compilation, lint, CI/workflows, startup/runtime, GUI, accessibility or numerical checks were run. Source fetch and blob-identity comparisons only.
- No PR merge or closure action was performed.
- `Modification_Register.txt` and the master/task registers require a separate append/update pass; no claim is made here that those registers were updated.

## Next source-reconciliation sequence

1. Continue inventorying older Madhuri PRs beyond the inspected set and identify replacement/supersession chains.
2. For each remaining PR, compare the exact source branch against the target's current file revisions; distinguish already-present, superseded, unique and unsafe historical changes.
3. Port only unique, still-valid source changes through the current Application/Core/UI ownership boundaries.
4. Update the canonical registers after the source dispositions are stable.
5. Fetch back all changed files and verify the target branch head.


## Additional older contribution dispositions — 2026-12-29

### PR #1682 — startup, phase-domain and multi-plugin exchange
- PR state: closed, unmerged draft; 31 files; historical branch based on an older continuation head.
- `core/application/network_exchange.py` is byte-identical between the PR branch and target: `9e8c222e0992a91759f920ea72c67c6de79add01`.
- `core/application/power_flow_exchange.py` is byte-identical: `a8013f576390bcccf79c8d35f932c6bf183b4541`.
- `core/model/endpoint_reference.py` is a different target revision and must be treated as a later canonical contract, not overwritten by the fork.
- Disposition: retain the exchange foundations; do not merge startup/workflow or historical branch changes wholesale.

### PR #1628 — physical instrumentation and electrical dynamics
- PR state: closed, unmerged draft; 78 files; branch description explicitly distinguishes integrated physical instrumentation from pending dynamics adaptation.
- `core/measurement/measurement_source.py` is byte-identical on target: `c287a83d246fc3ad3213b1607308d208fcb30bf0`.
- `core/application/instrumentation_wiring_schedule_export.py` is byte-identical on target: `5c8837823d991f70b0412e16ee3d73d82cce607b`.
- `core/application/services/project_instrumentation_service.py` is a later target revision; its change removes a redundant instrumentation import and clarifies the canonical Network/project-scope fence.
- Disposition: retain physical measurement-source and schedule foundations. Do not infer complete electrical-dynamics/network coupling from this PR; dynamics remain separately governed by the DAE/plugin contracts and their open engineering integration work.

### PR #1624 — instrumentation wiring schedule export
- PR state: closed, unmerged draft; 10 files.
- Export builder `core/application/instrumentation_wiring_schedule_export.py` is byte-identical on target: `5c8837823d991f70b0412e16ee3d73d82cce607b`.
- UI export panel is a later target revision with accessibility metadata, Application unbinding and stronger all-or-none publication rollback.
- Disposition: feature is present and improved; no cherry-pick.

### PR #1694 — versioned dynamic component and DAE foundation
- PR state: closed, unmerged draft; the PR description reports eight production files byte-identical on target.
- Independently confirmed `core/solver/dynamics/component_contract.py` (`132238fb81fbef385badeb1c0ae7399122678f2d`) and `core/solver/dynamics/dae_solver.py` (`5315504a11755a11dc4c5d9f95b929045125be6b`) are byte-identical.
- Disposition: retain the existing versioned component/DAE foundation. Heterogeneous network coupling, terminal current injection and validated physical model coverage remain explicit follow-up items; the PR is not evidence those are complete.

### PR #1871 — ANSI 24/32 generator relay foundations
- PR state: closed, unmerged draft; historical branch changed 195 files.
- Target `core/protection/generator_protection.py` and `core/protection/function_catalog.py` are later revisions, not copies of the PR branch. The target includes authenticated producer clock epoch continuity, broader engineering unit normalization and expanded ANSI function catalogue/settings contracts beyond the PR's PARTIAL-only relay state.
- Disposition: retain the more advanced target implementation. Do not import the historical 195-file branch; verify each further ANSI 24/32 acceptance gap independently.

### PR #1964 and #2007 — report document and reproducible package lineage
- PR #1964 is a closed, unmerged 317-file draft. Its `core/application/report_document.py` is superseded by a later target revision with strict immutable rehydration and additional validation.
- PR #2007 is a closed, unmerged 339-file draft. `core/application/report_package.py` is byte-identical between its branch and target: `8fff1d2034113b52d1ad07fd383c3d428ca7b824`.
- Disposition: retain current report document/package source; no wholesale branch merge. Report publication, persistence, archive lineage and engineer acceptance remain independently tracked.

## Reconciliation status update

The inspected contribution set now includes PRs #1682, #1628, #1624, #1694, #1871, #1964 and #2007 in addition to #2089, #2066, #2041, #2010 and #1968. These are source-level dispositions based on fetched file revisions and blob SHA comparisons. The complete historical Madhuri PR inventory is still not closed; the remaining older PRs and uninspected files of large historical branches remain open for reconciliation.


## Libraries, Control and commissioning contributions — 2026-12-29

### PR #1930 — commissioning units and cross-workspace qualification
- PR state: closed, unmerged draft.
- Target `core/protection/instrument_commissioning.py` retains the canonical unit policy (CT A/A; PT/CVT V/V) and is a later revision with stricter integer schema-version validation.
- Target `core/protection/protection_measurement_binding.py` is a later revision with recursive metadata freezing/thawing; the PR's shallow metadata/history handling is not to be restored.
- Target Library workspace contains model-instance inspection and the commissioning/measurement binding editor path.
- Disposition: unit policy and cross-workspace source are present in evolved form; no cherry-pick.

### PR #1929 / #1924 — Libraries workspace and Line/Cable engineering editor
- #1924 is merged; #1929 is closed unmerged. The target `ui/editors/library/library_workspace_view.py` is substantially more advanced than both historical source variants.
- The current Library workspace exposes Equipment Library, Model Library, Simulation Providers and Project Equipment; the Project Equipment view includes the typed Line/Cable engineering editor and Application-backed update path. The current view also includes Drawing Register integration and drawing source navigation added beyond the earlier contribution.
- Disposition: retain the current Library workspace and editor. Do not restore the older 26 KB workspace snapshot over the current 68 KB implementation.

### PR #1919 — engineer-facing project clone/fork
- PR state: merged.
- Target `ui/workspace/project_workspace_adapter.py` is a later revision; it exposes `duplicate_project()` through the canonical Application and includes additional project/document binding-generation observation and activation safeguards.
- Disposition: merged workflow retained in the evolved adapter.

### PRs #1914, #1911, #1910, #1900, #1898 and #1897 — Control authoring and lifecycle
- #1914 is explicitly superseded by the selective CTL-10 lifecycle rollback reconciliation; no separate source merge is needed.
- #1911 (CTL-07 stale-safe Action Binding), #1910 (CTL-06 signal connect/disconnect), #1900 (CTL-05 capability-driven Inspector), #1898 (CTL-03 Ladder authoring) and #1897 (CTL-02 Explorer) are merged.
- Target `core/control/component_capabilities.py` is byte-identical to #1900 (`2d50e81e6f62a89d84309aca5d119141a4d347c6`). Target Control service is substantially advanced beyond #1898 and includes FBD expression-binding and Control action-binding read/write paths. Target Control Explorer adds accessibility names/descriptions and keyboard focus behavior beyond #1897.
- Disposition: retain merged/evolved Control source. No older source replacement is warranted.

## Scope boundary

These source checks extend the inventory but do not exhaust every file in each historical PR. In particular, PRs #1628, #1871, #1964 and the large #2010/#1968 branches contain many unrelated or historical files; only their described purpose and representative production source were reconciled here. The remaining historical PRs and their unique source deltas must still be inventoried before declaring the complete Madhuri contribution set integrated.


## Dynamics and physical-instrumentation dependency reconciliation — 2026-12-29

### PR #1621 — composable dynamic-state and network-stage contracts
- PR state: closed, unmerged draft; its seven-file contribution added a second dynamic-component contract plus `component_assembly.py`, `derivative_assembly.py`, `dynamic_state_layout.py` and `network_coupling.py`.
- The PR's `component_contract.py` blob (`81271d5859bf5b3379e541d5baae6f37b4dcccff`) is not the target contract. Target `core/solver/dynamics/component_contract.py` is the later versioned contract (`132238fb81fbef385badeb1c0ae7399122678f2d`) with `DynamicComponent`, `DynamicStageContext`, `DynamicTerminalOutput`, `DynamicComponentTerminalBinding` and explicit initialization/evaluation provenance.
- PR #1621's `DynamicStateComponent` / `DynamicComponentInputs` / `DynamicTerminalInjection` API is incompatible with that target contract. Its `DynamicSystemStateLayout` also duplicates a machine-first combined layout concept while target `MultiMachineSystem` already owns machine state and integrates the later `DynamicComponentStateLayout`.
- Disposition: do not copy the four modules as-is or restore the old contract. Any required derivative/network-stage orchestration must be adapted to the target contract and existing MultiMachineSystem/DAESolver ownership as a new coherent implementation. The target still needs a separate explicit decision on heterogeneous terminal-current injection into the algebraic network solve.

### PR #1622 / #1305 / #1635 — physical instrumentation identity and target validation
- The physical source foundation is present in target `core/measurement/measurement_source.py` (byte-identical to #1628 source blob `c287a83d246fc3ad3213b1607308d208fcb30bf0`).
- Target owns the collection and target validator in `core/measurement/project_instrumentation.py`; `core/application/instrumentation.py` is now a compatibility re-export, not a second Application aggregate. The validator resolves canonical Network equipment and typed Transformer winding identities.
- Target `core/application/services/project_instrumentation_service.py` is a later project/activation-fenced transactional service. It uses the Core-owned collection and prevents invalid source/installation transitions.
- PR #1894 CT commissioning evidence is present byte-identically in target `core/application/ct_commissioning.py` (`cac9081b8f3affe34f096c1872d27a6b4c1647ea`).
- Disposition: physical source/installation and CT commissioning foundations are present in evolved target form; do not re-add a second collection or validator.

### PR #1623 — generator/load dynamics and transformer telemetry plugins
- PR state: closed, unmerged draft. The PR explicitly says it is a preservation tranche, not production integration; the shared Application composition is not instantiated by bootstrap/main, and no complete generator/load transient solver or shared DAE lifecycle is claimed.
- Comparing the PR head tree with the current target tree identifies 39 unique source paths absent from target, including generator/load dynamic plugin families, transformer telemetry modules, `core/application/electrical_dynamics_read_models.py` and `core/application/services/electrical_dynamics_composition.py`.
- These modules depend on #1621's superseded component contract and #1622's physical source contracts. The plugin implementations expect the older `DynamicStateComponent` / `DynamicComponentInputs` / `DynamicTerminalInjection` API, while target uses the newer #1694 `DynamicComponent` / `DynamicStageContext` / `DynamicTerminalOutput` API. The application composition is also not yet bound into the target Application bootstrap.
- Disposition: these 39 paths are a genuine unintegrated contribution family, but they are not safe to copy unchanged. Keep them explicitly pending a contract adapter/reimplementation and one Application-owned composition/lifecycle path. Do not claim generator/load/transformer plugin integration complete.

## Dynamics integration blocker and next implementation

- Preserve the target #1694 component contract and the existing `MultiMachineSystem` component layout as the sole current dynamic-component/state-layout authorities.
- Design one adapter from canonical Core equipment/terminal identities and project/activation/topology revisions to dynamic component bindings.
- Define the single accepted-step-aware orchestration boundary for component evaluation, machine derivative handoff, terminal output aggregation, algebraic network solve, rejected-step rollback and accepted-step state commit.
- Adapt or replace only the unique #1623 generator/load/transformer modules after their contract and host-service dependencies are reconciled. Do not instantiate plugin composition in bootstrap until those ownership and lifecycle contracts are explicit.
- No tests/imports/compilation/CI/workflows/startup/runtime/GUI/numerical checks were run.


### Target DAE/network-stage source audit

- Target `MultiMachineSystem.derivatives()` evaluates each registered `DynamicComponent` and collects its `DynamicComponentEvaluation`; it passes those evaluations to `DynamicComponentStateLayout.assemble_derivatives()` for the component state derivative vector. The current method does not consume `DynamicComponentEvaluation.terminal_outputs` as network current injections.
- Target `DAESolver.derivatives()` and `DAESolver.evaluate()` call `solve_algebraic_result(state, time)` before creating component stage contexts and invoking `MultiMachineSystem.derivatives()`. The current network-solver callback therefore does not receive the component terminal outputs from that same stage.
- The current `DynamicTerminalOutput` contract carries terminal identity, voltage/current/power values and electrical bases, but does not by itself provide an explicit phase-to-network-bus mapping. That mapping must be resolved from canonical Core terminal identity and topology; phase cannot be inferred from a display label.
- This confirms a concrete unintegrated part of #1621/#1623: component state derivatives are integrated into the DAE path, but component terminal injections are not yet coupled into the algebraic network stage. Do not mark heterogeneous generator/load network coupling complete.
- Required design: one accepted-step-aware algebraic coupling protocol that resolves canonical terminal/equipment identity, phase, bus, current base and topology revision; evaluates/reconciles component outputs; invokes the authoritative network solver; validates the returned voltage solution; and preserves rejected-stage state/feedback rollback. It must not create a second solver, state layout, or network topology owner.
