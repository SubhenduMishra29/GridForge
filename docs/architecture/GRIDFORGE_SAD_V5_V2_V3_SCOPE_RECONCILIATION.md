

# GridForge SAD V5 → V2/V3 Scope Reconciliation

**Source document:** `GF-SAD-2027-MASTER-V5` (user-supplied SAD; retrieved 2027-01-02; 117 text lines).  
**Implementation baseline:** `balance/engineering-workbench-continuation-2026-12-25` / PR #2022.  
**Decision status:** Architecture and product-scope disposition recorded; implementation status is not changed by this decision.  
**Verification boundary:** SAD text review, current PR #2022 description/register review, and targeted source fetch-back. No tests, imports, compilation, CI, startup, runtime, GUI, numerical or hardware checks performed.

## 1. Governing product decision

V2 is the dependable desktop electrical-engineering workbench: complete the foundational end-to-end engineer journeys, authoritative engineering models, project lifecycle, core studies, protection/control/instrumentation workflows, reports and essential interoperability. V3 is the expansion platform for advanced multi-physics breadth, accelerator-heavy computation, enterprise deployment, richer plugin distribution and large-scale collaboration.

Do not interpret this as a blanket rule that all features named in SAD V5 are absent. Existing V2 implementation must be retained and reconciled at source level. A SAD requirement is classified as **V2 IMPLEMENT**, **V2 FOUNDATION / V3 EXPANSION**, or **V3 CARRY-FORWARD**. Existing implementation evidence, remaining source work and acceptance are separate fields.

## 2. Architectural invariants — retain in V2

| SAD area | V2/V3 disposition | Decision |
|---|---|---|
| Strict headless Core | V2 IMPLEMENT / RETAIN | Preserve Core ownership of equipment, terminals, topology, validation and engineering-domain truth. No Qt, graphics, SLD or plugin UI dependency in Core. |
| Command-pattern mutation | V2 IMPLEMENT / RETAIN | Preserve UI → Controller → Command → Application → Core → Event → Read Model/Projection → UI. All engineering mutation remains Application-controlled and transactional. |
| Undo/redo and history | V2 IMPLEMENT | Complete all user-visible engineering operations, dependency-aware inverses and project lifecycle behavior; acceptance remains separately pending. |
| Single source of truth / multi-view | V2 IMPLEMENT | One canonical equipment identity; SLD, Control, Protection, Instrumentation, TCC, reports and BOM are domain-specific projections/adapters, not duplicated physical assets. Non-power assets and domain aggregates retain their proper owners. |
| Immutable state snapshots | V2 FOUNDATION / NOT A SECOND BUS | Keep typed Application events and authoritative read services/projections. Detached immutable study/project snapshots are appropriate at execution boundaries; do not add a competing universal snapshot broadcast mechanism. |
| Deterministic provenance | V2 IMPLEMENT | Preserve project ID, activation generation, document/revision identity, study ID and source revision in commands, events, results and reports. Keep document, engineering and presentation revisions distinct. |
| Safe recovery | V2 IMPLEMENT | Complete deterministic recovery, rollback-failure handling and read-only recovery behavior using existing Application/project recovery owners. Do not create a parallel recovery authority. |
| Repository layout | RETAIN V2 | Do not rename `core/application/` to SAD's `app/` or create duplicate `compute/`/SDK layers merely to mirror its illustrative directory labels. |

## 3. Workbench and engineer operations

**V2 IMPLEMENT / COMPLETE:** retain the current multi-region engineering workbench, not SAD's simplified five-zone layout as a replacement. Complete independent region sizing/visibility/restore, workspace lifecycle, accessible diagnostics, keyboard operation, save/discard/cancel, project/revision state, cross-workspace navigation and complete engineer journeys.

**V2 IMPLEMENT / COMPLETE:** SLD equipment creation and distinct symbol identity; terminal/endpoint topology; wire conversion and insertion; CT/VT/PT/CVT arrangements; grounding/neutral/earth topology; reconnect from either endpoint; dependency-aware deletion; undo/redo; Inspector; save/close/reopen; project activation and stale-operation fencing. Do not replace the frozen SLDModel/SLDConnection ownership rules with a generic canvas graph.

**V2 IMPLEMENT / COMPLETE:** Control/FBD authoring, persistence, execution invocation, signal mapping, physical-versus-logical separation, and qualified measurement-channel consumption. Protection relay/function configuration, CT association, TCC, grading, zones, breaker duty, IEC 61850 mapping and provenance. Instrumentation source/terminal/profile/acquisition/commissioning lifecycle. Studies result navigation, archive/comparison and Reports lifecycle.

**V2 FOUNDATION / V3 EXPANSION:** Composite-network and multi-scenario revision trees may be developed in V2 only to the extent required by the existing project/revision and study workflows. Large-scale hierarchical portfolio management and enterprise scenario orchestration carry to V3.

**SAD claims requiring restraint:** Voltage-matched defaults may be offered only when sourced from validated equipment-library data and shown as editable defaults; never imply that an arbitrary newly placed network is automatically electrically solvable. Manifest-generated multi-tab editors are not a reason to bypass explicit domain-owned Inspector/editor contracts. Universal canvas state preservation must not compromise project/document identity or stale-view fencing.

## 4. Studies and engineering algorithms

### V2 implementation scope

Complete and make dependable the foundational study workflows already within V2's product scope:
- Balanced load flow and the supported unbalanced/phase-domain load-flow paths, with explicit model/solver capability reporting.
- Short-circuit studies including supported fault types, phase/conductor identity and exact result provenance.
- Motor starting/dynamics and transient-stability workflows already represented by canonical StudyService and solver contracts.
- Protection studies, TCC operating-time/coordination evidence, zone reachability/grading, breaker-duty evidence and sequence-of-events foundations.
- Essential cable/thermal, grounding, power-quality/harmonic and arc-flash capabilities only where the current V2 study architecture and validated solver implementations support them; missing capabilities must be explicitly scoped and not inferred from SAD prose.
- Study case authoring, execution/cancellation/status, result storage, archive/comparison, reporting, stale-source detection and project save/reopen.

V2 completion means correct engineering inputs, validated equations/limits, explicit unsupported states, deterministic provenance, failure handling and usable end-to-end workflows. It does not mean implementing every listed solver family in SAD V5.

### V2 foundation / V3 expansion

Establish extensible study request/configuration/result contracts and solver composition without creating another scheduler, event bus, result store or lifecycle manager. Carry the following advanced breadth to V3 unless a separately approved V2 requirement demonstrates otherwise:
- Optimal Power Flow and advanced capacitor-placement optimization.
- Continuation power flow / voltage-collapse tracing.
- N-2 and large batched contingency campaigns.
- Full EMT solver suite (Dommel nodal conductance, microsecond-step switching/TRV, lightning surge, ferroresonance and nonlinear transformer inrush).
- 8,760-hour QSTS at portfolio scale, Monte Carlo reliability and SAIDI/SAIFI studies.
- Advanced BESS sizing/dispatch, PV/renewables and microgrid optimization.
- Expanded electrothermal co-simulation and broad multi-domain DAE solver coverage.

An advanced solver may be selectively promoted into V2 only by an explicit product decision, validated scope and implementation plan; no SAD table entry alone promotes it.

## 5. Compute architecture

**V2 IMPLEMENT:** CPU is the portable required baseline for supported calculations. Define typed backend capability reporting, explicit algorithm/backend compatibility, cancellation, progress/status, deterministic fallback and result provenance. Backend selection must be observable and fail closed for explicitly requested unsupported execution.

**V2 FOUNDATION / V3 EXPANSION:** keep backend adapters narrow and solver-owned. A generic compute abstraction must not become a second Application scheduler or plugin framework.

**V3 CARRY-FORWARD:** broad CUDA/cuSPARSE/cuSOLVER acceleration, batched GPU contingency/trajectory workloads, GPU EMT/QSTS, workload/power-budget routing, and NPU/INT8/GNN inference for while-you-draw violation screening or OPF/TCC warm starts. Hardware presence or an ONNX provider is not evidence that a particular engineering algorithm runs on that device. Do not claim sub-millisecond latency, <5 W, deterministic equivalence or accelerator support without measured and numerically validated evidence.

## 6. Plugin, instrumentation and signal architecture

**V2 IMPLEMENT:** preserve distinct existing UI plugin lifecycle and headless Application StudyService lifecycle. Reuse ApplicationEventBus, StudyService, canonical StudyResult/result lookup, command/transaction services, project persistence, read models and diagnostics. Plugin code owns domain-specific equations, input interpretation, result schemas and genuinely plugin-specific presentation. Host composition and cleanup must be explicit.

**V2 FOUNDATION:** define typed, provenance-bearing boundaries between physical measurement acquisition, MeasurementChannels, Protection decisions, Control execution, equipment models and study solvers. Keep analog/digital signal semantics, producer identity, Core equipment/terminal identity, timestamp/clock domain, quality, commissioning and project/activation identity distinct. Do not adopt a universal SecondarySignalFrame bus unless a concrete cross-domain contract is demonstrated and reconciled with these owners.

**V3 CARRY-FORWARD:** a stable cross-domain third-party Plugin SDK, distributable sandbox/isolation, signed plugin packages, richer manifest-driven palette/editor generation, declarative plugin UI schemas and broad external ecosystem. Concrete SDK API remains provisional until materially different reference plugins prove a stable shared contract. Do not introduce `IInstrumentPlugin`, `IControlLogicPlugin`, `IEquipmentPhysicsPlugin` as mandatory universal base classes merely because SAD names them.

**V3 CARRY-FORWARD:** broad custom asset plug-ins exposing Norton equivalents/Ybus stamping. V2 Core must first retain a safe, validated equipment/model contribution contract and prevent plugins from directly mutating Network registries, transaction history or solver internals.

## 7. Persistence, interoperability and reporting

**V2 IMPLEMENT / RETAIN:** canonical `.gridforge` ZIP package contract (manifest/package schema/version plus project engineering data and SLD/layout scope), project save/reopen/history/migration, and Application-owned project lifecycle. SAD's `.gfproj` SQLite bundle is not a replacement format. Keep presentation geometry separate from Core electrical truth.

**V2 IMPLEMENT:** essential engineering deliverables and reliable exports already in the V2 Reports scope; COMTRADE import/overlay and essential IEC 61850 SCL/IED mapping required by Protection/Control journeys; CAD exchange needed for the V2 Electrical CAD scope only to the approved DXF/DWG subset. Every adapter must preserve identity, units, provenance and unsupported-data diagnostics.

**V2 FOUNDATION / V3 EXPANSION:** versioned import/export adapter contracts and explicit loss/round-trip reporting.

**V3 CARRY-FORWARD:** PostgreSQL normalized enterprise topology, TimescaleDB transient oscillography, JSONB physics payloads, enterprise multi-user services, REST/gRPC streaming, server-side GPU solver nodes, web/WebGL clients and portfolio-scale collaboration. These require a separately designed security, tenancy, consistency, migration, offline and deployment architecture; they must not alter the V2 desktop project-package contract by implication.

**V3 CARRY-FORWARD:** broad bidirectional CIM RDF/XML and full-fidelity DWG exchange beyond the approved V2 interoperability subset.

## 8. QA/QC, concurrency and recovery

**V2 IMPLEMENT:** audit-relevant command identity/timestamp and before/after evidence where supported by the existing command/history model; explicit Prepared/Verified/Approved role assignments governed by configurable organisational policy; project revision and study provenance; actionable diagnostics; safe failed-transaction and failed-project-activation recovery. Do not hard-code different people/job titles for approval roles.

**V2 FOUNDATION / V3 EXPANSION:** define structural topology fingerprint semantics separately from recovery-payload hashes and document/engineering/presentation revisions. Cache keys must include all relevant model, configuration, solver and source revisions. Never use a hash to bypass engineering validation.

**V3 CARRY-FORWARD:** enterprise multi-user optimistic concurrency/If-Match transaction sequencing, shared server-side revision arbitration, high-frequency transient time-series storage and enterprise audit/compliance retention. A SHA-256 topology hash is not by itself a concurrency-control system.

**Recovery decision:** ROLLBACK_FAILED quarantine and READ_ONLY_SAFEMODE are desirable V2 safety requirements where rollback/migration failure can corrupt a project; implement through existing recovery ownership. Enterprise backup orchestration and distributed recovery coordination remain V3.

## 9. SAD requirements disposition summary

| SAD requirement | Disposition |
|---|---|
| Headless Core, command path, canonical identity, projections | V2 IMPLEMENT / RETAIN |
| SLD, Control, Protection, Instrumentation and complete engineer journeys | V2 IMPLEMENT |
| Workbench ergonomics, accessibility, diagnostics and lifecycle | V2 IMPLEMENT |
| Foundational load flow, short circuit, motor/transient and Protection studies | V2 IMPLEMENT / close existing gaps |
| Study lifecycle, provenance, reports, archive and comparison | V2 IMPLEMENT |
| CPU baseline, backend capability/fallback contracts | V2 IMPLEMENT |
| Recovery, audit evidence and project package integrity | V2 IMPLEMENT |
| Essential IEC 61850, COMTRADE and approved CAD exchange | V2 IMPLEMENT |
| Advanced OPF, continuation PF, N-2, full EMT, QSTS, Monte Carlo | V3 CARRY-FORWARD |
| CUDA-scale solver acceleration and NPU/AI screening | V3 CARRY-FORWARD; V2 adapter foundation only |
| General third-party sandboxed Plugin SDK and manifest auto-UI | V3 CARRY-FORWARD; V2 reuse/ownership foundation |
| Universal SecondarySignalFrame | NOT ADOPTED as proposed; use typed domain-owned contracts |
| SQLite `.gfproj` replacement | REJECT for V2; preserve `.gridforge` |
| PostgreSQL/TimescaleDB enterprise topology/telemetry | V3 CARRY-FORWARD |
| REST/gRPC/WebGL client-server deployment | V3 CARRY-FORWARD |
| Full CIM/DWG bidirectional exchange | V3 CARRY-FORWARD beyond V2 approved subset |
| Enterprise distributed concurrency and retention | V3 CARRY-FORWARD |

## 10. Source evidence and limitations

Targeted source fetch-back on the #2022 continuation confirms:
- `core/application/command_manager.py` owns command handler resolution, transactions, undo journals and redo re-execution.
- `core/application/application.py` is the public facade for commands, reads, events, history, project lifecycle and studies.
- `core/application/study.py` defines detached study execution context with project ID, activation generation, source revision and topology snapshot provenance, and imports the current load-flow, short-circuit, transient-stability and Protection configuration contracts.
- `core/application/event_bus.py` provides the canonical headless Application event bus.
- `core/application/project_lifecycle.py` owns project loading/saving/duplication and project activation composition.
- `docs/architecture/GRIDFORGE_V2_SHARED_PLUGIN_SDK_ARCHITECTURE.md` and `docs/architecture/GRIDFORGE_V2_PLUGIN_REUSE_MATRIX.md` explicitly prohibit duplicate schedulers, event buses, result stores, transaction managers and plugin lifecycle authorities.
- `core/persistence/project_package.py` is the project-package boundary referenced by project lifecycle.

Not established by this targeted review: complete solver-family implementation, numerical correctness, accelerator execution, GUI behavior, full persistence round-trip, full standards conformance, performance claims or acceptance. SAD V5's section 2 diagram was not present in the retrieved text (only “Show Code / Download diagram SVG” placeholders); no decisions are inferred from an unavailable diagram.

## 11. Execution rule

The existing #2022 work order remains authoritative for V2 source implementation. This reconciliation does not reorder or close its active WB/A3 tasks, does not declare any capability complete, and does not authorize tests/CI/runtime/GUI/numerical work. Add missing V2 requirements to the existing canonical task IDs where they already exist; create new task IDs only after checking all registers for collisions. V3 items remain in a clearly labelled carry-forward backlog and must not be implemented opportunistically in V2.
