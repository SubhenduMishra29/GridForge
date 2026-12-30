# DAE Component-to-Network Coupling Contract — 2026-12-29

## Purpose

Define the safe integration boundary for the unintegrated Madhuri PR #1621/#1623 dynamic generator, load and transformer component families. This is a source-level contract decision, not numerical acceptance or production-readiness evidence.

## Canonical authorities retained

- `core/solver/dynamics/component_contract.py` is the solver-neutral, versioned dynamic-component contract.
- `DynamicComponent` owns pure component initialization/evaluation against immutable `DynamicStageContext`.
- `DynamicComponentEvaluation` carries component state derivatives and typed `DynamicTerminalOutput` records.
- `DynamicComponentStateLayout` is the only heterogeneous component state pack/unpack/derivative-layout authority.
- `MultiMachineSystem` owns the combined machine + heterogeneous component global state vector.
- `DAESolver` owns the DAE derivative/evaluation coordination and receives an algebraic network solver callback.
- Core `Network`, its canonical `TopologySnapshot`, and its phase-domain conductor graph remain the only topology and physical conductor authorities.
- Application owns project/activation-scoped binding capture and study composition. No solver/UI module may reach into mutable Application state.

## Verified source facts

1. `DynamicComponentTerminalBinding` currently captures component ID, equipment ID/type, exact Core terminal role, Bus ID, project ID, activation generation and topology revision.
2. The binding does not yet capture a physical conductor ID/role or explicit phase mapping.
3. `DynamicTerminalOutput` carries per-unit terminal voltage/current, active/reactive power, current base, power base, positive-into-network sign convention and optional canonical `DynamicTerminalIdentity`.
4. `resolve_component_terminal_outputs()` resolves only exact `(equipment_id, terminal_role)` identities against captured component bindings; legacy labels are rejected.
5. Core phase-domain conductor nodes carry explicit `conductor_id`, `conductor_role`, equipment/terminal identity, optional Bus identity and topology endpoint reference. The phase-domain graph is not an SLD graphics model.
6. `DAESolver.network_solver` currently accepts only `(state, time)`; it cannot receive component current injections.
7. `DAESolver.derivatives()` and `evaluate()` solve the algebraic network first, then create component contexts and call `MultiMachineSystem.derivatives()`.
8. `MultiMachineSystem.derivatives()` evaluates component physics and assembles component state derivatives, but discards the returned `terminal_outputs` after evaluation.
9. Consequently, the current solver supports heterogeneous component state derivatives but does not couple those components' terminal current outputs into the algebraic network solve.

## Required contract layers

### A. Application-captured terminal/conductor binding

The Application must capture a detached immutable binding from:
- component identity;
- Core equipment identity and exact terminal role;
- physical phase-domain conductor identity and conductor role;
- canonical Bus/network injection node identity;
- project ID, activation generation and topology revision;
- electrical base and units required for current conversion.

The binding must be resolved against one current, clean Core topology snapshot. Stale project, activation or topology provenance must fail closed. A terminal with ambiguous or multiple unresolved conductor paths cannot be injected. Do not infer phase from labels, terminal order, symbol placement or nominal equipment type.

### B. Typed component output aggregation

The solver boundary must accept only outputs with exact canonical Core terminal identity and a matching captured binding. It must:
- reject legacy opaque labels for network injection;
- reject duplicate terminal/conductor outputs and duplicate component bindings;
- preserve the declared positive-into-network sign convention;
- convert current using explicit component and network bases (including phase/line convention where applicable);
- aggregate currents only when they share the same canonical network injection node and compatible electrical bases;
- retain per-component/per-terminal provenance for diagnostics.

### C. Algebraic network solve coupling

A single DAE stage needs a coupled algebraic protocol. Component terminal currents may depend on terminal voltages, while the network voltage solution depends on those currents. Therefore a single sequential pass (network solve, then component evaluation) is not a valid general coupling algorithm.

The coupling authority must provide an explicitly selected method for solving the simultaneous algebraic relation:
- a network solver callback that accepts typed component injections, or
- a documented iterative/coupled solver strategy with explicit convergence, residual, conditioning, damping/continuation and rejection evidence.

Do not silently introduce a fixed-point iteration or treat a legacy mapping callback as verified. Every accepted coupled solution must bind voltage, injection, topology revision, stage time, residual and conditioning evidence into the same `AlgebraicNetworkSolution` provenance.

### D. Stage purity and integration semantics

Component evaluation must remain deterministic/pure for a given state, stage time, voltage/input context and captured provenance. Intermediate RK/trapezoidal stages must not mutate committed Application or plugin state. Rejected stages must not publish results or advance accepted-step state. Any future stateful plugin lifecycle must define an explicit accepted-step commit boundary and rollback semantics before it is registered in the DAE.

### E. Ownership and API boundary

- Core owns physical topology/conductor identities and electrical object state.
- Application captures project-scoped bindings and owns plugin composition/lifecycle.
- Solver owns state integration, component evaluation and the coupled algebraic solve protocol.
- Plugins implement the versioned physics contract only; they do not create network topology, mutate Core, or own a competing integrator/state layout.
- UI only presents the resulting read models and diagnostics.

## Explicit non-goals

- Do not copy PR #1621's obsolete `DynamicStateComponent`, `DynamicComponentInputs`, `DynamicTerminalInjection` contract or duplicate state-layout modules.
- Do not copy PR #1623's 39 historical plugin/composition paths unchanged.
- Do not add a second network solver, network topology registry, component state layout or project equipment registry.
- Do not infer conductor phase from display labels or terminal order.
- Do not wire plugin composition into bootstrap before binding capture, coupled solve quality, cancellation, activation fencing and accepted-step semantics are defined.
- Do not mark transient studies, generator/load dynamics or transformer dynamics as complete based on source presence alone.

## Next implementation slice

1. Inspect canonical phase-domain graph/snapshot APIs and define deterministic resolution from Core equipment terminal identity to one or more conductor nodes and network injection nodes.
2. Define the electrical base conversion contract, including phase/line and positive-current conventions.
3. Add an immutable, solver-neutral coupled injection input/result contract with strict provenance and validation.
4. Adapt one minimal generator plugin to the current `DynamicComponent` API without activating it in Application bootstrap.
5. Only after that, define the algebraic network solver extension and integrate it with `DAESolver` using explicit quality/rejection semantics.
6. Adapt remaining generator/load/transformer plugin families and Application composition after the first vertical slice is source-reconciled.

## Verification boundary

Source-only inspection and documentation updates only. No tests, imports, compilation, lint, CI/workflows, startup/runtime, GUI, accessibility or numerical checks were run. No PR was merged or closed. PR #2022 remains unmerged.


## 2026-12-30 — First implementation slice: conductor binding identity contract

- Added `DynamicComponentConductorBinding` to `core/solver/dynamics/component_contract.py` and exported it from the dynamics package.
- The immutable record captures exact component/equipment/terminal identity, physical conductor ID and role, equipment-side conductor node, Bus-side conductor node, Bus attachment identity, Bus ID, project, activation generation and topology revision.
- Added `validate_component_conductor_bindings()` to reject empty or unsupported identities, duplicate conductor bindings, duplicate Bus injection-node bindings, mixed terminal identities and stale project/activation/topology provenance.
- This is identity-contract groundwork only. It does not yet capture bindings from the Core phase-domain graph, define current-base conversion, emit typed current injections, or couple the injections into the DAE algebraic solve. No transient component/network integration is enabled by this change.
- Next in the same workstream: capture these records from the exact current `PhaseDomainConductorNetwork` and canonical Bus attachment references; then define explicit current-base conversion before any injection path is added.
- Verification: GitHub source fetch-back only. No tests/imports/compilation/CI/workflows/startup/runtime/GUI/numerical checks were run.


## 2026-12-30 — Second implementation slice: canonical Core graph capture

- Added explicit `conductor_roles` to the persistent `DynamicMachineModelAssociation` contract and its dictionary round-trip. Empty remains the legacy/default state; no phase inventory is assumed.
- Extended the existing single-terminal physical-conductor projection to support Core `SynchronousMachine` equipment, which owns exactly one canonical Terminal.
- Extended `Network.build_phase_domain_conductor_snapshot()` to accept the explicit Application-supplied conductor inventory without mutating Core topology.
- Added `resolve_dynamic_component_conductor_bindings()`: it requires the authoritative clean Network snapshot and matching phase-domain graph provenance, checks exact equipment/terminal/Bus attachment identity, and resolves the physical conductor through explicit CONTINUITY edges to the exact Bus attachment and Busbar nodes.
- Wired StudyPreparationService to capture bindings only when every dynamic association supplies an explicit conductor inventory; partial inventories are rejected. Existing associations with no conductor inventory retain their legacy preparation path and do not receive a conductor binding.
- Carried the typed binding records into `DetachedTransientNetworkState` and `PreparedTransientStability` provenance, with project/activation/topology, component identity, uniqueness and Bus-membership validation.
- This remains binding capture/provenance only. It does not yet convert current bases, form conductor-current injections, or feed dynamic outputs into the DAE algebraic solve. Dynamic network coupling remains incomplete and is not claimed enabled.
- Verification: GitHub source fetch-back only. No tests/imports/compilation/CI/workflows/startup/runtime/GUI/numerical checks were run.


## 2026-12-30 — Third implementation slice: explicit current-base conversion

- Reused the canonical `core.base.per_unit.PerUnitSystem`; no parallel per-unit framework was introduced.
- Extended `DynamicTerminalOutput` with optional explicit `voltage_base_kv` and `base_convention`. The converter refuses outputs that omit either field.
- Added `DynamicCurrentBaseConversion` and `convert_dynamic_terminal_current_to_system_pu()`. The supported contract is deliberately narrow: balanced three-phase, line-to-line RMS kV voltage bases, three-phase MVA power bases and line-current RMS amperes.
- The converter validates that the declared component current base agrees with `MVA / (sqrt(3) × kV)`, converts the component per-unit current to physical amperes, then to the system per-unit current base. The system base uses the prepared Study's explicit system MVA and Bus voltage base.
- This is terminal/positive-sequence base conversion only. It does not map positive-sequence current to individual A/B/C conductor currents, perform sequence transformations, or inject current into the DAE algebraic network. Physical conductor binding and numerical phase-domain coupling remain separate, unfinished tasks.
- Existing DynamicTerminalOutput construction remains source-compatible because the new declarations are optional; however, conversion fails closed until the component explicitly supplies them.
- Verification: source fetch-back only. No tests/imports/compilation/CI/workflows/startup/runtime/GUI/numerical checks were run.


## 2026-12-30 — Fourth implementation slice: typed ABC conductor-current injections

- Added `phase_sequence` to `DynamicTerminalOutput`; phase sequence is optional for compatibility but mandatory for conductor mapping.
- Added immutable `DynamicConductorCurrentInjection` records carrying exact Core equipment/conductor/Bus node identities, physical amperes, system per-unit current and project/activation/topology provenance.
- Added `map_positive_sequence_current_to_conductors()`. It accepts only an explicitly declared ABC or ACB positive-sequence convention, a matching validated current-base conversion, and exactly one A/B/C binding for the same equipment terminal and Bus.
- The mapper applies the corresponding 120-degree phase rotation and emits one typed current record per physical phase conductor. It does not synthesize neutral, earth, shield or auxiliary currents; those require a separate physical model.
- These records are not yet consumed by `TransientNetworkSolver`. The existing solver remains a positive-sequence bus-phasor Y-bus and explicitly rejects component-backed coupling. A validated sequence reduction and iterative DAE algebraic coupling contract are still required before enabling network injection.
- Verification: GitHub source fetch-back only. No tests/imports/compilation/CI/workflows/startup/runtime/GUI/numerical checks were run.


## 2026-12-30 — Fifth implementation slice: ABC to positive-sequence current reduction

- Added an explicit `phase_sequence` field to every typed physical-conductor current injection. The value is preserved from the dynamic component output; it is not inferred from conductor identity.
- Added `DynamicPositiveSequenceCurrentInjection` as an auditable reduction result with component/equipment/terminal/Bus identity, physical current, system per-unit current, phase sequence, conductor IDs and lifecycle provenance.
- Added `reduce_abc_conductor_injections_to_positive_sequence()`. It groups by exact component/equipment/terminal/Bus and provenance, requires exactly one A/B/C injection and three distinct conductor and Bus-attachment identities, then applies the appropriate ABC or ACB symmetrical-component projection.
- This reduction is valid only for the declared balanced positive-sequence contribution. It does not create zero- or negative-sequence network response, neutral/earth return current, or phase-domain fault behaviour.
- The reduced records are not yet consumed by `TransientNetworkSolver`; no component evaluator is yet connected to the application bootstrap transient execution path. Solver injection, iterative DAE stage convergence and application runtime component construction remain open.
- Verification: GitHub source fetch-back only. No tests/imports/compilation/CI/workflows/startup/runtime/GUI/numerical checks were run.


## 2026-12-30 — Sixth implementation slice: project-owned dynamic-component model association

- Source review correction: `MultiMachineSystem` already supports registration, deterministic state layout, component state packing and typed component derivative evaluation. `DAESolver` already accepts a component context provider. The missing production path is the project-owned model definition/factory, preparation, component registration and network-current coupling—not the generic component protocol or state layout itself.
- Added `DynamicComponentModelAssociation` and `DynamicComponentModelRegistry` beside the existing machine-model association. Each association carries exact component/equipment identity, model ID/version, project/activation provenance and immutable JSON-compatible model configuration.
- Configuration accepts only deterministic JSON-compatible values: string-keyed mappings, ordered arrays, strings, booleans, integers, finite floats and null. Unsupported objects, sets and non-finite numeric values fail closed.
- Added serialization/deserialization methods and public Analysis exports. This is the authored association boundary only: it is not yet wired into `.gridforge` persistence, project activation/snapshotting, model factory dispatch, study preparation, component initialization or bootstrap registration.
- No concrete component physics or model version has been invented. No component is instantiated from an unrecognized model ID/version.
- Verification: GitHub source fetch-back only. No tests/imports/compilation/CI/workflows/startup/runtime/GUI/numerical checks.


## 2026-12-30 — Seventh implementation slice: canonical package persistence and activation snapshot

- Added optional canonical `dynamic_component_models` collection to `.gridforge/project.json`; older-schema migration supplies an empty collection, while current-schema packages that omit this optional field load as empty without rewriting the source payload (preserving existing project-history digests).
- Load validates association records and resets their activation-generation fence to the new project's initial generation. Save validates type, project scope, single-generation scope, unique component identity and existence of the referenced Core equipment identity before serialization.
- Canonical project validation rejects malformed collections and invalid association payloads. Clone/fork duplication rebinds project identity and resets activation generation to 1; authored model identity/configuration and equipment references are retained.
- `LoadedProject` now exposes the collection. The composition root owns a project-scoped `DynamicComponentModelRegistry`, activates it with the current lifecycle generation, clears it on close and restores it during lifecycle rollback. Project save passes its authoritative registry snapshot.
- `ProjectSnapshot` carries immutable dynamic component associations. Application snapshot capture and draft study snapshot derivation preserve the exact project and activation scope.
- Migration defaults missing `dynamic_component_models` to an empty array for legacy and current-schema packages.
- This does not yet provide model factory dispatch, model-specific configuration validation, initial-state/equilibrium construction, solver registration or network current coupling.
- Verification: source fetch-back only. No tests/imports/compilation/CI/workflows/startup/runtime/GUI/numerical checks.


## 2026-12-30 — Eighth implementation slice: exact model/version factory dispatch

- Added `DynamicComponentModelFactory` protocol and Application-owned `DynamicComponentModelFactoryRegistry` in the solver dynamics public API. Registration is explicit and keyed by exact `(model_id, model_version)`; duplicate keys are rejected and no version fallback or model aliasing is permitted.
- Factory configuration validation receives the persisted immutable configuration through a read-only mapping and must validate in place (returning no replacement). Validation exceptions are contextualized with component/model identity.
- `StudyPreparationService.prepare_transient_stability()` now validates every persisted generic component association against the exact factory version, project/activation provenance and canonical detached Core equipment identity before transient preparation continues.
- The composition root creates and exposes the registry on Application and supplies it to study preparation. There are currently no production dynamic-component factories registered. A persisted association with an unknown/unavailable model therefore fails closed; no component is silently skipped or substituted.
- This slice does not instantiate component physics, derive equilibrium states, register components with `MultiMachineSystem`, or couple current injections into the DAE/network solver.
- Verification: source fetch-back only. No tests/imports/compilation/CI/workflows/startup/runtime/GUI/numerical checks.

## 2026-12-30 — Ninth implementation slice: component construction and equilibrium-validation boundary

- Extended the exact-version factory protocol with an explicit `create_component(association)` operation. A registered factory must now both validate its immutable configuration and construct a component; validation-only registrations are no longer sufficient.
- Added `DynamicComponentModelFactoryRegistry.create_and_initialize()`. It checks the supplied detached `DynamicStageContext` against the association's exact project and activation generation, requires operating-point terminal voltage data, constructs through the exact model/version factory, and verifies the returned component identity against the persisted association.
- Initialization must return the canonical `DynamicInitializationResult`; state dimensions are checked against the component descriptors and equilibrium evidence must be verified within its declared tolerance. Construction/initialization failures are contextualized and fail closed.
- The method deliberately accepts a caller-supplied context; it does not yet build that context from Power Flow bus phasors and canonical terminal bindings. No production component factory is registered, so no generic component physics is executable yet.
- Next dependency: derive a detached per-component Power Flow initialization context from exact successful PF result/snapshot identity, terminal-to-Bus bindings and source revision, then pass it to this boundary. Component registration and network-current coupling remain open.
- Verification: source fetch-back only. No tests/imports/compilation/CI/workflows/startup/runtime/GUI/numerical checks were run.

## 2026-12-30 — Tenth implementation slice: Power Flow operating-point context capture

- StudyPreparationService now resolves each generic dynamic component's persisted equipment identity to the exact detached Core Network object, its unique owned Core terminal and the unique canonical TopologySnapshot Bus attachment. It captures this as a DynamicComponentTerminalBinding in the same detached transient input as the existing machine bindings.
- PreparedTransientStability.from_power_flow now derives the component's initial terminal voltage from the exact successful PowerFlowResult already checked against the prepared Power Flow snapshot ID, bus ordering and source model/topology revision. Voltage magnitude and angle are taken from the matching canonical Bus index; the angle is radians, consistent with the existing DynamicInitialStatePreparation implementation.
- The initialization context carries exact project, activation, topology, Power Flow snapshot, source revision, equipment/terminal/Bus identity, Bus voltage base, system MVA base and voltage convention. It does not infer equipment base or synthesize additional terminals.
- The exact-version factory constructs and initializes each component. Initialization evidence must echo every context provenance field, match the declared state dimensions and report verified equilibrium residual within its declared tolerance.
- PreparedTransientStability retains the constructed component objects and immutable initialization records, and includes model identity, declared state descriptors, initial state and equilibrium/provenance evidence in its study manifest.
- This is operating-point initialization only. Components are not yet registered with MultiMachineSystem; their terminal current outputs are not injected into TransientNetworkSolver; iterative DAE stage coupling and accepted-step integration remain open.
- Verification: source fetch-back/static source inspection only. No tests/imports/compilation/CI/workflows/startup/runtime/GUI/numerical checks were performed.

- Follow-up hardening: the exact-version factory boundary now requires the canonical JSON-encoded equipment/terminal key and all Power Flow provenance fields; it rejects a context whose topology revision or equipment identity contradicts the association. PreparedTransientStability also retains each immutable persisted association/configuration alongside the constructed component and initialization evidence. Study preparation rejects duplicate Core equipment or component identities across the synchronous-machine and generic-component registries.

## 2026-12-30 — Eleventh implementation slice: prepared dynamic-system registration

- PreparedTransientStability now owns a deterministic MultiMachineSystem containing its already-prepared synchronous machines and all exact-version generic DynamicComponent instances constructed and equilibrium-initialized from the captured Power Flow operating point.
- The combined global initial state is assembled from the existing prepared synchronous-machine state vector and the retained generic DynamicInitializationResult.state values. Machine slices use the public deterministic state_layout; generic component slices use the component state layout. The final vector must match the system state size and contain only finite values.
- The prepared object retains the scoped system and immutable tuple representation of the combined initial state. Registration does not call initialize() a second time, so it does not replace or silently recompute the retained equilibrium evidence.
- TransientNetworkSolver still explicitly rejects nonzero component_count. This registration slice therefore does not enable simulation or alter network/DAE solving. Component output evaluation, terminal current injection, iterative algebraic coupling and accepted-step semantics remain pending.
- Verification: source fetch-back/static inspection only. No tests/imports/compilation/CI/workflows/startup/runtime/GUI/numerical checks.

- Provenance follow-through: the transient study manifest now records the combined dynamic-system model family, machine/component counts, global state size, deterministic machine and component slices, and the exact combined initial state. Component slice offsets are expressed in the combined vector after the synchronous-machine region.

## 2026-12-30 — Twelfth implementation slice: Application execution-path binding

- Corrected the transient-stability Application composition root to consume PreparedTransientStability.dynamic_system rather than constructing a new machine-only MultiMachineSystem(prepared.machines). The prepared combined initial state is now the state passed to TransientStabilityAnalysis.
- Added an explicit Application-level refusal when the prepared system contains generic dynamic components. The current transient network algebraic solver does not yet consume their terminal-current injections; the study now fails with a specific explanation rather than silently dropping prepared components and running an incomplete machine-only study.
- The low-level DAESolver and MultiMachineSystem provide a component-context provider/evaluation path. PreparedTransientStability now supplies the production detached stage-context provider, resolving each component's exact captured Core terminal binding against complete stage Bus phasors, explicit Bus voltage base and project/activation/topology/source-revision provenance.
- No heterogeneous component execution or network coupling is enabled. Solver current injection and iterative algebraic coupling remain open.
- Verification: source fetch-back/static inspection only. No tests/imports/compilation/CI/workflows/startup/runtime/GUI/numerical checks.


### 2026-12-30 — Studies STD-08 DAE stage-context provider
- Added an immutable DynamicStageContext extension that carries exact terminal-to-Bus identity and the corresponding explicit voltage base separately from the complete stage Bus-voltage map.
- PreparedTransientStability now builds per-component stage contexts only from its captured Core terminal bindings, exact project/activation/topology/source revision, detached Bus voltage bases and current DAE-stage Bus phasors. It rejects stale/missing/ambiguous bindings, incomplete Bus voltage coverage and missing voltage bases.
- The provider is a detached-snapshot contract; it does not query live Network objects or infer terminal identities. DAE execution remains blocked for generic components until component terminal outputs are resolved and injected into the same-stage algebraic network solve.
- Source fetch-back only. No tests/imports/compilation/CI/workflows/startup/runtime/GUI/numerical checks.


### 2026-12-30 — Studies STD-08 exact conductor-current mapping
- Added PreparedTransientStability.component_current_injections(), which resolves typed component terminal outputs only through the exact captured Core terminal binding and physical-conductor binding set.
- The mapping requires the explicit three-phase ABC/ACB sequence, complete A/B/C conductor identity set, component current/power/voltage bases, prepared system MVA base and bound Bus voltage base. Existing base-conversion logic is reused to calculate physical amperes and system per-unit current.
- DynamicConductorCurrentInjection now carries explicit positive-into-network direction and all component/system base values alongside equipment terminal, conductor, Core conductor-node, Bus conductor-node, Bus attachment, project, activation and topology identities.
- Neutral, earth, shield, pilot, unbalanced and incomplete conductor sets remain rejected by this positive-sequence mapper; they require separate physical models. These records are not yet injected into the algebraic network solver.
- Source fetch-back only; no tests/imports/compilation/CI/workflows/startup/runtime/GUI/numerical checks.


## 2026-12-30 — Fourteenth implementation slice: exact component output to conductor-current mapping

- Added a PreparedTransientStability boundary that resolves every typed DynamicTerminalOutput against the exact captured component/Core terminal binding and the matching physical-conductor binding set.
- The boundary validates project, activation and topology provenance on both binding layers, requires the prepared system MVA base and the bound Bus voltage base, and reuses the canonical PerUnitSystem-backed current conversion.
- The currently supported mapping is intentionally limited to complete balanced ABC/ACB positive-sequence terminals with exactly one A, B and C conductor. Neutral, earth, shield, pilot, auxiliary, unbalanced and incomplete conductor paths are rejected; they are not approximated as balanced phase current.
- DynamicConductorCurrentInjection now records physical amperes, system per-unit current, positive-into-network direction, component and system MVA/kV bases, exact conductor/node/attachment/Bus identity and lifecycle provenance.
- This creates detached physical injection records only. No records are yet passed to TransientNetworkSolver or a DAE algebraic callback; same-stage coupled solve, convergence evidence and accepted/rejected-step semantics remain open.
- Source fetch-back only; no tests/imports/compilation/CI/workflows/startup/runtime/GUI/numerical checks.
 

## 2026-12-30 — Fifteenth implementation slice: typed algebraic injection input/result contracts

- Added immutable DynamicAlgebraicInjectionInput, DynamicAlgebraicInjectionNode and DynamicAlgebraicInjectionResult contracts. The result is cryptographically bound to the exact canonical input fingerprint and carries stage time, topology/source revision, acceptance status, Bus voltages, residual and conditioning evidence.
- Positive-sequence reduction now retains the exact A/B/C Bus conductor-node IDs and attachment IDs, explicit system MVA/kV bases and positive-into-network direction. It rejects inconsistent phase bases/directions or repeated Bus conductor nodes.
- Added deterministic exact-Bus aggregation: multiple component terminal contributions may sum only at the same canonical Bus ID, with matching project, activation generation, topology revision and compatible system bases. Every aggregate retains its component/equipment/terminal and physical conductor provenance; duplicate component-terminal contributions are rejected.
- PreparedTransientStability.build_algebraic_injection_input() checks each physical injection against the prepared study's exact captured conductor binding and Bus voltage base before constructing the immutable input. Canonical SHA-256 fingerprint covers stage, lifecycle/source revisions, exact Bus nodes, currents, bases and retained conductor/attachment identities.
- The typed result contract requires accepted status to include finite residual and conditioning evidence within declared limits. Rejected/non-converged/singular/ill-conditioned statuses remain explicit.
- This is contract and detached-input preparation only. TransientNetworkSolver does not yet consume these inputs, and no coupled result is produced. Same-stage voltage/current iteration, solver integration and DAE accepted/rejected-step semantics remain open.
- Source fetch-back only; no tests/imports/compilation/CI/workflows/startup/runtime/GUI/numerical checks.


## 2026-12-30 — Sixteenth implementation slice: transient network source-vector consumption

- TransientNetworkSolver now accepts an optional DynamicAlgebraicInjectionInput; when generic dynamic components are registered, omission is rejected rather than interpreted as zero current.
- Before assembly, the solver validates exact project/activation/source revision, source-topology revision, DAE stage time, system MVA base, Bus voltage bases, registered component identities and all three phase conductor/equipment-node/Bus-node/attachment identities against the detached Core conductor bindings.
- The solver adds each already-aggregated positive-sequence per-unit current to the RHS source vector at the exact Bus index after ideal-switch contraction. The declared positive_into_network convention is consistent with the network equation Y V = I. Contributions that land on the same contracted ideal-switch node naturally sum in the numerical source vector while retaining distinct canonical Bus provenance.
- Island partitioning now treats component current injections as supported dynamic sources, preventing component-only energized islands from being incorrectly classified under the zero-voltage/no-source policy.
- TransientNetworkRuntime.solve() forwards the typed input and its prepared system/Bus voltage bases. Event-state detached views now retain the original Core terminal/conductor bindings; binding provenance is checked against the immutable source topology revision, not the event-local switching revision. The detached network no longer incorrectly requires generic component IDs to appear in the synchronous-machine switching-path registry.
- AlgebraicNetworkSolution can carry a DynamicAlgebraicInjectionResult bound to the exact input fingerprint and source revision, with solver acceptance, Bus voltages, residual and conditioning evidence.
- Boundary: the DAE still calls the network callback without constructing and supplying a component injection input. Therefore this slice does not enable heterogeneous transient execution or solve the voltage-dependent same-stage fixed-point problem. Bootstrap's existing fail-closed boundary remains authoritative. Next: DAE stage evaluation and iterative voltage/current coupling with explicit convergence/rejection and accepted-step semantics.
- Source fetch-back only; no tests/imports/compilation/CI/workflows/startup/runtime/GUI/numerical checks.
