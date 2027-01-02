# GridForge SAD V6 — V2/V3 Scope and Architecture Reconciliation

**Source:** `GF-SAD-2027-FINAL-V6` (user-supplied SAD, 2027-01-02)  
**Repository baseline:** `SubhenduMishra29/GridForge`, branch `balance/engineering-workbench-continuation-2026-12-25`  
**Governing architecture:** GridForge V2 Core / Application / UI boundaries, canonical `.gridforge` project package, existing Application lifecycle, StudyService, event bus, result archive and plugin reuse contracts.  
**Relationship to V5:** This document supersedes the V5 disposition only where V6 adds or clarifies requirements. Existing V5 decisions remain in force unless explicitly amended below.

## 1. Executive disposition

SAD V6 is a richer product and workflow specification, not a replacement architecture. It usefully specifies classic high-density engineering UI behavior, multi-view study presentation, equipment insertion, instrumentation, automation, study breadth and enterprise deployment. It also contains proposals that conflict with GridForge's frozen V2 ownership and persistence contracts.

**V2 objective:** deliver a dependable desktop engineering workbench with complete, evidence-bearing foundational journeys across SLD, Control, Protection, Instrumentation, Studies and Reports. Implement bounded, standards-grounded calculation capabilities with explicit input readiness, provenance, diagnostics and acceptance. Complete existing source gaps before expanding breadth.

**V3 objective:** expand advanced study breadth/fidelity, large-scale multi-physics orchestration, high-performance compute, enterprise deployment, broad interoperability and third-party extensibility.

A SAD capability is not considered implemented because it appears in a diagram, requirement table, architecture README or plugin proposal. Status remains tied to source evidence and authorized acceptance.

## 2. V6-to-current-source findings

### 2.1 Workbench and SLD
- Existing V2 source has a dense multi-region workbench, independent region/splitter ownership, SLD document tabs and selection-aware presentation. These are the baseline; V6's exact 3-tier chrome, fixed 36px strips and colors are design guidance, not hard architectural constraints.
- Existing SLD projection has read-only Power Flow result annotations, live-measurement annotations and transient playback overlays. This is a useful V2 foundation. It does not establish every V6 synchronized SLD/TCC/SOE/modal-analysis viewport or all result overlay families.
- Series insertion, PT/CVT shunt attachment and Line/Cable branch replacement are distinct source paths and electrical contracts. Preserve the insertion matrix; do not implement a universal generic drop-on-wire mutation.
- Smart defaults must come only from validated, versioned equipment libraries or explicit engineer input. Incomplete or estimated values must be identified; do not make arbitrary placements appear solvable.
- Generic manifest-driven editor generation is not required for V2. Use typed, domain-owned Inspector/editor contracts. A generic third-party manifest-driven editor framework is V3.

### 2.2 Studies and solver coverage
- The canonical StudyService and typed Study Case contracts already cover Power Flow, Short-Circuit, Transient Stability, Contingency and Protection. Study Case persistence remains a V2 gap under STD-001.
- Power Flow, Short-Circuit, Contingency and Transient Stability have Application/bootstrap handler paths. Short-Circuit cooperative cancellation remains partial (STD-003/STD-006).
- The motor-dynamics extension is an experimental plugin with a CPU dq transient solver and optional CUDA batch dispatch. Its own documentation says end-to-end and numerical reference validation remain outstanding; several motor phenomena and starter variants are outside its present model. It is not an accepted motor-start suite.
- Core contains a declared-parameter lumped conductor thermal model and optional distributed conductor thermal profile. The V2 thermal requirements document defines a broader equipment thermal programme (transformer-first, then critical cable/line/motor/busbar/generator classes), but the presence of a conductor model is not completion of that programme.
- Explicit phase-domain grounding/electrode/earth-return topology exists. A validated IEEE 80 ground-grid step/touch calculation journey was not established in the scoped source search.
- Dedicated harmonic-study and IEEE 1584 arc-flash calculation implementations were not located in the scoped source search. This is a bounded search finding, not proof that no related numerical primitives exist anywhere.
- IEEE 485 battery sizing and full power-quality / reliability study workflows were not established in the scoped source search.
- Existing relay/TCC, Protection study and SOE/evidence work must be reused; do not create a parallel protection solver or a second result authority.

### 2.3 Control, instrumentation and plugins
- Existing Control baseline has a Ladder editor and partial Execute Cycle lifecycle. The Control completion register says native FBD is not established; CTL-006 must therefore be treated as a V2 implementation requirement, not silently considered delivered. CFC/ST/SFC remain V3 unless separately approved.
- Debugging/trace/breakpoints and Force/override policy are open under CTL-011/CTL-012. V2 should provide deterministic simulation/debugging and a safe, explicitly authorized, scoped, time-limited and audited simulation override. Live hardware forcing must not be inferred from a UI toggle.
- Instrumentation already has canonical MeasurementChannel management and CT/PT/CVT binding/wiring foundations. V2 must complete instrument schedules, physical wiring, ratios/polarity/phase/units/quality, burden and commissioning evidence across SLD/Control/Protection. Detailed nonlinear CT saturation/remanence and broad instrument physics models are staged as V3 extensions unless a bounded V2 model is separately specified and validated.
- Reuse the existing plugin platform and Application StudyService lifecycle. The V6 `IInstrumentPlugin`, `IControlLogicPlugin`, `IEquipmentPhysicsPlugin` names are capability examples only; do not make these three universal mandatory base classes. No duplicate scheduler, event bus, result store, transaction manager or plugin lifecycle authority.
- The internal Motor Dynamics extension must register through the canonical StudyService and use canonical Application events/results. General sandboxed third-party SDK, signed package distribution and broad plugin marketplace are V3.

## 3. V2 implementation scope

### 3.1 Shared workbench and engineering journeys
1. Complete current high-density workbench shell, compact toolbars, project/revision/save-state chrome, independent region resizing, hide/restore/maximize, keyboard navigation and accessibility.
2. Complete SLD multi-document lifecycle and active document/selection continuity.
3. Add bounded synchronized companion analysis viewports where they materially support an engineer journey (initially SLD with TCC/result/SOE views); preserve independent document identity and selection.
4. Complete non-destructive, read-only result overlays for supported successful/current results. Overlay refresh must not mutate Core or SLD authoring state, destroy graphics items, or clear valid selection. Reject stale, mismatched or ineligible evidence.
5. Complete supported insertion journeys with explicit electrical contracts: CT series, PT/CVT shunt, supported switching equipment series insertion, and Line/Cable branch replacement. Preserve route geometry, endpoint identities, undo/redo and rollback.
6. Complete typed equipment editing, validated library defaults, diagnostics, project persistence, recovery and save/close/reopen journeys.

### 3.2 Foundational engineering studies
V2 should provide validated, bounded baseline journeys, not claim every advanced solver family in V6 is complete:
- Power Flow: balanced baseline and only those unbalanced formulations whose phase-domain models and reference cases are validated.
- Short-Circuit: supported 3PH, SLG, LL and DLG cases across validated sequence/phase-domain networks; explicit unsupported-case diagnostics and cooperative cancellation.
- Contingency: dependable N-1 screening and result navigation.
- Transient Stability: electromechanical machine/system dynamics with event manifests, result waveforms and provenance; not EMT.
- Protection: TCC/coordination, fault-scenario evaluation, breaker duty and SOE evidence with clear non-operating versus authorized operating boundaries.
- Motor start: validated CPU reference workflow for a declared motor model and bounded starter configuration (begin with DOL); preserve the experimental plugin's status until reference-case, end-to-end and engineering validation. Additional starter methods and detailed multiphysics are staged.
- Power quality: a bounded harmonic spectrum/THD and frequency-scan baseline only after the required source, load, impedance and harmonic model contracts and reference cases are implemented.
- Thermal: complete the existing V2 critical-equipment thermal architecture, beginning with transformer-first priority and validated cable/conductor thermal rating; preserve model readiness, explicit environmental/material inputs, sample alignment, provenance and save/reopen. Do not infer thermal gradients from lumped models.
- Grounding: preserve explicit grounding topology; implement a bounded IEEE 80 step/touch baseline only with declared soil/electrode/grid inputs and validated reference cases.
- Arc flash: implement a bounded IEEE 1584 incident-energy/PPE workflow only with complete equipment, enclosure, gap, electrode, working-distance, arcing-current, clearing-time and standards-edition inputs; otherwise fail closed as not ready.
- DC battery sizing: a bounded IEEE 485 sizing workflow may be V2 when duty cycle, autonomy, temperature, ageing, end voltage and charger assumptions are explicit and validated.

### 3.3 Control and instrumentation
- Complete Ladder authoring/execution lifecycle, native FBD typed blocks/ports/wiring/validation/execution/persistence, and the end-to-end SLD–Control–Instrumentation–Protection mapping.
- Complete run/step/reset/stop, trace, live values, diagnostics, event history and project save/reopen.
- Define safe simulation-only force/override policy with role/capability authorization, scope, expiry, explicit revert, immutable audit and prohibition on silently bypassing Protection interlocks.
- Complete CT/PT/CVT and field instrument wiring/schedules, ratio/polarity/phase/quantity/units/quality, burden where supported, commissioning and cross-workspace diagnostics.
- Keep physical equipment, SLD symbols, measurement channels, protection functions and control logic as distinct domain-owned identities connected by explicit references.

## 4. V3 carry-forward

- OPF, security-constrained OPF, continuation P-V/Q-V, large N-2/N-3 campaign optimization and broad contingency portfolio execution.
- Full EMT (microsecond switching, TRV, lightning, ferroresonance, detailed inrush and switching phenomena), detailed multi-domain PLC/EMT co-simulation.
- Portfolio 8,760-hour QSTS, Monte Carlo reliability/SAIDI/SAIFI, advanced renewable/BESS/microgrid optimization and fleet-scale studies.
- Advanced motor starter families, detailed nonlinear CT saturation/remanence and higher-fidelity equipment-specific multiphysics beyond validated V2 baselines.
- Advanced harmonic network studies and large scenario campaigns beyond the bounded V2 baseline.
- GPU acceleration for validated sparse/batched workloads; GPU EMT/QSTS/contingency; NPU/GNN inference and AI warm-starts. CPU remains the portable baseline. No latency, power or throughput claim without reproducible benchmark evidence and declared hardware.
- General third-party sandboxed plugin SDK, signed package distribution, manifest-driven editor generation and broad plugin ecosystem.
- PostgreSQL/TimescaleDB enterprise persistence, multi-tenant server, REST/gRPC APIs, server-side compute, WebGL and distributed multi-user concurrency.
- Broad bidirectional CIM RDF/XML and full-fidelity DWG interoperability beyond the approved V2 exchange subset.
- CFC, ST and SFC authoring/runtime unless separately promoted into a V2 scope decision.

## 5. Architecture decisions — reject literal V6 adoption where it conflicts

| V6 proposal | GridForge decision |
|---|---|
| Rename `app/` and `compute/` as architectural layers | Keep current `core/`, `core/application/`, solver/provider and UI ownership. Directory names in SAD diagrams are illustrative, not a migration requirement. |
| One universal `SecondarySignalFrame` bus | Reject. Use typed, provenance-bearing MeasurementChannel, control I/O, relay input and other domain contracts with explicit source/terminal, quality, time and project/revision identity. |
| Every asset is one Core object projected unchanged into SLD, Control, TCC, Ladder and BOM | Refine. Canonical physical equipment identity is shared where appropriate; SLD symbols, control logic, protection functions, measurement channels, study cases and reports remain separate domain-owned entities. |
| SHA-256 topology hash guarantees all cache validity | Reject as sole authority. Keep document, model, topology, presentation, case/configuration and activation revisions distinct. Hashes are integrity/fingerprint aids, not substitutes for revision and provenance checks. |
| Zero-copy buffers / gRPC / REST between Core and compute | Reject as a Core boundary. Use detached typed snapshots and narrow in-process solver/provider contracts. REST/gRPC belong to a future external Application/service boundary. |
| Replace `.gridforge` with `.gfproj` SQLite/JSON | Reject for V2. Preserve canonical ZIP `manifest.json` + `project.json`. SQLite may be considered as an internal/enterprise adapter only after a separate migration and compatibility decision. |
| Canonical world-mm geometry for all engineering data | Do not impose on Core topology or all domains. Define explicit SLD document coordinate units/transforms and physical units separately; never infer electrical connectivity from drawing geometry. |
| Fixed UI pixel widths/colors as architecture | Treat as visual design tokens/reference guidance, not domain invariants. Retain the current resizable workbench architecture. |
| CUDA/NPU performance claims as requirements | Reject unsupported thresholds. Advertise only implemented and validated capability, with CPU fallback and provenance. |

## 6. Register and execution instructions

- Preserve existing task IDs and WB/A3 implementation order. Use WB-016 for synchronized companion viewport/overlay integration and STD-019 for V6 additional foundational study coverage; both IDs were checked against the current facility register before creation.
- Correct CTL-006 from generic follow-on scope to an explicit V2 requirement: FBD is not established in source and requires implementation. Keep CTL-011/012 open for debugging and safe force/override.
- Continue to track Study Case save/reopen/deletion under STD-001 and Short-Circuit cancellation under STD-003/STD-006.
- Do not mark a capability complete from this scope allocation. Do not change PR status, merge or close any PR.
- Source-only audit; no tests, imports, compilation, CI/workflows, startup, runtime, GUI, numerical, hardware or performance checks are implied or claimed.


## 6. Physical Engineering / CAD / Panel Design / BOQ proposal addendum

The separate user-supplied physical engineering proposal was reviewed against the current #2022 source and allocated in `docs/architecture/GRIDFORGE_PHYSICAL_ENGINEERING_CAD_PANEL_ROUTING_BOQ_V2_V3_DISPOSITION.md`.

- **V2:** complete existing CAD-01/02/03 Drawing Register and multi-page lifecycle; bounded DXF import/export with explicit units/transforms/provenance; 2D Panel Design/GA and configurable clearance rules; reproducible schedule-derived engineering QTO. Do not require 3D routing for V2 electrical studies or QTO.
- **V3:** 3D substation/room and parametric cubicle modelling; constrained cable-tray/trench/gantry routing; per-segment fill and installation-condition thermal coordination; route-derived cable lengths; advanced procurement/tender BOQ.
- **Architecture:** preserve Core equipment/topology identity, Application commands/transactions/revisions/events/persistence, UI-only geometry/rendering, `.gridforge`, DrawingPlan and Drawing Register. Electrical Cable length for impedance must remain distinct from installed route length. Do not use SLD coordinates as physical plant coordinates or infer connectivity from drawings.
- **Prototype disposition:** do not port `spatial_boq_engine.py`. Static review found path-cost accumulation, tray-capacity lifecycle, routing-constraint, clearance-envelope, DXF export and BOQ rule defects. Details and corrective requirements are in the linked disposition document.

This addendum changes scope allocation only. No new facility is marked implemented or accepted; no production code, tests, runtime, GUI, ODA, numerical routing or engineering acceptance was performed.
