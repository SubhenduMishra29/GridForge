# 8I-21 — GridForge Engineer Journey and Functional Traceability Register (EJ-FTR)

**Status:** Baseline formalisation — pending journey-by-journey functional audit  
**Repository:** `SubhenduMishra29/GridForge`  
**Branch:** `research/gridforge-v3-architecture-register`  
**Register ID:** EJ-FTR-001  
**Reference project:** 33/11 kV cement-plant electrical distribution and 11/0.415 kV industrial distribution  
**Precedence:** This register supersedes the next isolated Inspector audit as the immediate research activity. Inspector/property-editor auditing is paused until the end-to-end journey baseline is established.

---

## 1. Purpose

Define and later audit GridForge as an engineering product through the complete lifecycle of one representative industrial electrical project. The unit of audit is an engineer's task and its end-to-end outcome—not an isolated widget, inspector, dialog, scene item, command, or module.

The register is a requirements and evidence baseline. It does **not** assert that any listed capability is implemented, complete, correct, or production-ready. Every capability must be classified from repository evidence and, where applicable, observable application behaviour.

## 2. Representative industrial project

Use a realistic cement-plant distribution project with the following illustrative scope:

- Utility/incoming supply at 33 kV, incoming switching and protection.
- 33/11 kV power transformers, 11 kV switchgear, bus sections and bus couplers.
- 11 kV outgoing feeders supplying plant transformers, large motors and distribution loads.
- 11/0.415 kV transformers, LV switchboards/MCCs and representative 415 V motors.
- Typical loads: crusher, raw mill, kiln auxiliaries, fans, pumps, compressors and conveyors.
- CTs, PTs/CVTs, meters, measurement channels and protection relays.
- Breaker trip/close circuits, interlocks, permissives, control logic, status and feedback.
- Power-flow, short-circuit, protection and dynamic studies where supported by the product.
- Engineering validation, project save/reopen, revision and handover evidence.

This is a reference test project, not a claim that all these functions exist today. Numerical ratings, impedances, fault levels, relay settings and operating cases must be supplied as explicit project inputs or clearly labelled assumptions. Do not silently invent design data or present illustrative values as approved engineering settings.

## 3. Product and architecture invariants

1. Preserve the frozen separation: **Core = equipment/terminals/topology/connectivity/validation/studies/results; Application = commands/services/mutation/events/read models; UI/SLD = interaction/projection/rendering.**
2. Respect the flow: **UI → Controller → Command → Application → Core → Event → Projection → UI.**
3. No Qt, QGraphicsItem, SLD scene object or UI-owned presentation type may leak into Core.
4. Electrical equipment and its SLD symbol are separate objects with explicit identity/association.
5. A visual wire, symbol adjacency or scene attachment is not proof of electrical connectivity. Connectivity must be represented and validated in the engineering model.
6. All engineering actions must have defined preconditions, state changes, validation, feedback, failure handling and persistence behaviour.
7. A failed or cancelled action must not leave partial or contradictory state.
8. Project save/reopen must preserve engineering identity and relationships, not merely the visible drawing.
9. Existing project/package contract remains respected: `.gridforge` ZIP with `manifest.json` for package/schema/version metadata and `project.json` for SLD scope plus Core equipment/topology/layout; no external dependencies.
10. Thermal modelling is explicitly deferred and is not an acceptance dependency for this register.
11. Do not use CI/test execution as a substitute for the user's requested functional acceptance. No tests/CI are requested as part of this research-register authoring step.
12. Do not close issues or claim defects corrected from audit commentary alone. Corrections count only when reconciled into the authoritative `main` branch.

## 4. Journey roles and cross-workspace ownership

| Role / journey | Primary responsibility | Required handoff |
|---|---|---|
| E-01 Electrical engineer | Project, network, SLD, equipment, terminals and connectivity | Validated electrical network to instrumentation/protection/studies |
| I-01 Instrumentation engineer | CT/PT/CVT, meters, measurement points, ratios, signal wiring and tracing | Verified measurement inputs and signal paths to protection/control/studies |
| P-01 Protection engineer | Relay functions, settings, inputs, trip logic, breaker association and coordination | Protection decisions and trip/operate paths to control and study workflows |
| C-01 Control engineer | Commands, feedback, permissives, interlocks, modes and logic | Executable/traceable control behaviour connected to plant equipment |
| S-01 Study engineer | Study cases, input completeness, execution, diagnostics and results | Reproducible results linked to project revision and assumptions |
| O-01 Commissioning/operations engineer | Point-to-point checks, functional checks, status, commands and operational scenarios | Commissioning evidence and outstanding punch items |
| X-01 Owner/reviewer | Completeness, deviations, assumptions, revision and approval | Reviewable, auditable engineering handover |

The same project model and identifiers must be used across workspaces. Handoffs must not require re-creating equipment, terminals, signals, relay inputs or study objects as unrelated duplicates.

## 5. End-to-end journey stages

| Stage | Engineer outcome | Key actions | Exit evidence |
|---|---|---|---|
| J00 Project initiation | A defined, identifiable project exists | Create/open project; define name, scope, units, frequency, voltage levels, design basis and assumptions | Project identity, design basis and saved initial revision |
| J01 System architecture | Supply and distribution philosophy is represented | Define sources, voltage levels, transformer stages, buses, sections, couplers and distribution hierarchy | Reviewable one-line architecture and network boundary |
| J02 SLD authoring | Electrical equipment and symbols can be authored efficiently | Palette search, preview, placement, rotation, movement, selection, deletion, labels, terminal display and connection tools | SLD represents intended equipment without symbol/model ambiguity |
| J03 Equipment engineering | Each item has usable engineering data | Create/configure equipment; edit ratings, impedance, connection, manufacturer/type data where supported; validate required fields | Equipment records with explicit units, provenance and completeness state |
| J04 Connectivity and topology | The network is electrically connected and verifiable | Connect terminal-to-terminal, equipment-to-bus, bus-to-breaker-to-bus, feeder chains; inspect terminal state; trace paths; detect islands/open ends/invalid joins | Core topology and connectivity validation, not merely drawn lines |
| J05 Instrumentation | Measurement devices and channels are associated correctly | Insert CT in series and PT/CVT in shunt as appropriate; configure ratios/polarity/burden where supported; add meters/channels; wire and trace signals | Measurement chain from primary network to consuming meter/relay/control/study point |
| J06 Protection | Fault detection and interruption paths are represented | Configure relay functions/settings; associate CT/PT inputs; map trip outputs to breaker/control inputs; define interlocks and coordination cases | Traceable sensing → decision → trip command → breaker response path |
| J07 Control | Plant operating behaviour is represented and inspectable | Define command/feedback points, permissives, interlocks, local/remote modes, start/stop sequences and abnormal response | Traceable input/logic/output/feedback behaviour and unresolved logic diagnostics |
| J08 Studies | Supported analyses can be prepared and run on a defined revision | Select study type; define operating/fault cases; validate input data; execute; inspect progress and diagnostics | Reproducible study case, input revision, execution status and result set |
| J09 Result interpretation | Engineer can verify and act on results | Inspect loading, voltage, fault quantities, relay response, stability/control response and warnings as applicable | Results linked to model revision, assumptions, limits and corrective actions |
| J10 Persistence and revision | Project survives normal engineering lifecycle | Save, close, reopen, edit, undo/redo, revision and recover from failed operations | Reopened project retains object identity, topology, layout, signals, protection, control and results/references as specified |
| J11 Handover | Another engineer can review and continue the work | Completeness review, deviations, assumptions, reports, revision, approval and punch list | Auditable handover package and explicit unresolved items |

## 6. Functional traceability register

**Status vocabulary:** NS = Not yet assessed; Verified = supported by direct evidence; Partial = workflow exists but is incomplete; Failed = reproducible requirement failure; Blocked = prerequisite or dependency prevents assessment; N/A = justified non-applicability. Initial status for every requirement is **NS** until audited.

| Requirement ID | Stage | Functional requirement / traceable outcome | Required evidence / acceptance condition | Initial status |
|---|---|---|---|---|
| EJ-PRJ-001 | J00 | Create a new project with stable identity | New project opens into the intended engineering workspace and has persistent identity | NS |
| EJ-PRJ-002 | J00 | Define project units, frequency, voltage levels and design assumptions | Inputs are explicit, validated and visible to downstream workflows | NS |
| EJ-PRJ-003 | J00 | Reopen an existing project | Correct project identity and engineering state are restored | NS |
| EJ-SYS-001 | J01 | Represent multiple voltage levels and source boundaries | Voltage-level hierarchy is explicit and valid | NS |
| EJ-SYS-002 | J01 | Represent transformer stages and bus sections | Equipment and topology correspond to the distribution philosophy | NS |
| EJ-SLD-001 | J02 | Place equipment from a searchable palette with preview/commit semantics | Preview does not mutate Core; commit creates one Core object and its separate symbol | NS |
| EJ-SLD-002 | J02 | Rotate equipment during insertion and after placement | Orientation is predictable and persisted without changing electrical identity | NS |
| EJ-SLD-003 | J02 | Select, move, label, delete and reconnect placed equipment | UI action maps to a defined application operation and preserves valid model state | NS |
| EJ-SLD-004 | J02 | Show terminal markers and terminal identity | Engineer can identify valid connection points without guessing | NS |
| EJ-SLD-005 | J02 | Render symbols independently from equipment models | Symbol deletion/movement does not silently corrupt or duplicate Core equipment | NS |
| EJ-EQP-001 | J03 | Configure required electrical ratings and parameters | Fields have correct units, validation and persisted values | NS |
| EJ-EQP-002 | J03 | Support transformer, motor, generator, breaker, bus and load data appropriate to their models | Type-specific data is available and semantically validated | NS |
| EJ-EQP-003 | J03 | Create and configure cable/line models | Length, conductor/model parameters and electrical data affect the network model where supported | NS |
| EJ-CON-001 | J04 | Connect equipment terminals to bus terminals | Valid terminal compatibility and a real Core connectivity relation are established | NS |
| EJ-CON-002 | J04 | Connect bus → breaker → bus | Both breaker terminals participate in the intended topology; no bypass or false bus-to-bus shortcut | NS |
| EJ-CON-003 | J04 | Connect multi-equipment feeder chains | Every segment is represented as intended and traceable end to end | NS |
| EJ-CON-004 | J04 | Prevent invalid same-equipment terminal self-connection | Invalid connection is rejected with actionable feedback and no partial mutation | NS |
| EJ-CON-005 | J04 | Trace connectivity from any selected terminal/equipment | Trace follows Core topology, identifies endpoints and reports open/disconnected paths | NS |
| EJ-CON-006 | J04 | Validate islands, open terminals, incompatible joins and duplicate/ambiguous connections | Diagnostics identify affected objects and explain corrective action | NS |
| EJ-INS-001 | J05 | Insert CT in series with the primary circuit | Primary path is split/reconnected correctly; CT secondary measurement interface is distinct | NS |
| EJ-INS-002 | J05 | Insert PT/CVT as a shunt measurement device | Primary connection does not incorrectly interrupt the feeder; measurement interface is distinct | NS |
| EJ-INS-003 | J05 | Configure instrument ratio, polarity and supported measurement characteristics | Values and units are validated and available to consumers | NS |
| EJ-INS-004 | J05 | Connect instrument outputs to meters, relay inputs or measurement channels | Signal identity, source, destination and wiring are traceable | NS |
| EJ-INS-005 | J05 | Trace a measurement from primary quantity to consumer | Engineer can follow source → instrument → signal → consumer and inspect broken links | NS |
| EJ-PROT-001 | J06 | Configure protection relay and supported functions | Relay model, function enablement and settings are explicit and validated | NS |
| EJ-PROT-002 | J06 | Associate CT/PT measurement inputs with relay functions | Correct instrument channel and scaling reach the intended relay input | NS |
| EJ-PROT-003 | J06 | Represent relay decision and trip output | Protection decision is distinct from physical breaker command/operation | NS |
| EJ-PROT-004 | J06 | Connect trip output to intended breaker and represent breaker response | End-to-end trip path is traceable and invalid/missing links are diagnosed | NS |
| EJ-PROT-005 | J06 | Define and inspect coordination/selectivity cases where supported | Settings and curves/results are linked to the same network and case revision | NS |
| EJ-CTRL-001 | J07 | Define command, status and feedback points | Signal direction, type, source and destination are explicit | NS |
| EJ-CTRL-002 | J07 | Define permissives, interlocks and operating modes | Logic dependencies are inspectable and invalid references are diagnosed | NS |
| EJ-CTRL-003 | J07 | Trace control input → logic → output → equipment feedback | Engineer can follow the full control loop and identify missing links | NS |
| EJ-CTRL-004 | J07 | Represent safe failure/abnormal response | Loss of signal, failed permissive or unavailable equipment produces defined, inspectable behaviour | NS |
| EJ-STU-001 | J08 | Create a study case against a defined project revision | Study inputs, operating state and assumptions are recorded | NS |
| EJ-STU-002 | J08 | Validate required model data before study execution | Missing/invalid inputs are reported with object-level diagnostics | NS |
| EJ-STU-003 | J08 | Execute supported power-flow analysis | Run status, convergence/diagnostics and result provenance are available | NS |
| EJ-STU-004 | J08 | Execute supported short-circuit analysis | Fault case, network assumptions and result provenance are available | NS |
| EJ-STU-005 | J08 | Execute supported transient stability/dynamic analysis | Dynamic model and initial-condition requirements are explicit; results are inspectable | NS |
| EJ-STU-006 | J08 | Execute supported protection analysis | Relay settings, instrument inputs, fault case and breaker/trip model are linked | NS |
| EJ-RES-001 | J09 | Inspect engineering results in context | Result points back to relevant equipment, terminal, case and project revision | NS |
| EJ-RES-002 | J09 | Distinguish errors, warnings, assumptions and informational messages | Severity and corrective action are clear; no false pass state | NS |
| EJ-RES-003 | J09 | Compare study cases/revisions where supported | Compared cases and differences are identifiable and reproducible | NS |
| EJ-PER-001 | J10 | Save and reopen the complete project | Equipment, topology, symbols/layout and engineering relationships survive round trip | NS |
| EJ-PER-002 | J10 | Preserve instrumentation, protection and control associations | No dangling or silently reconstructed relationships after reopen | NS |
| EJ-PER-003 | J10 | Undo/redo supported engineering mutations | Model and UI projections remain consistent after undo/redo | NS |
| EJ-PER-004 | J10 | Recover from failed/cancelled mutation | No partial object, orphan symbol, dangling terminal or stale projection remains | NS |
| EJ-HO-001 | J11 | Produce a completeness and deviation summary | Complete, partial, blocked and unresolved requirements are listed | NS |
| EJ-HO-002 | J11 | Hand over assumptions, revision and study evidence | Reviewer can identify what was designed, analysed, assumed and left unresolved | NS |
| EJ-HO-003 | J11 | Continue engineering from the handed-over project | Recipient can reopen and continue without reconstructing the project | NS |

## 7. Cross-cutting functional contracts

Each requirement must additionally be checked against these contracts:

- **Identity:** stable IDs for project, equipment, symbol, terminal, connection, instrument, signal, relay, control point, study case and result.
- **Ownership:** each datum has one authoritative owner; UI projections do not become alternate sources of truth.
- **Units and semantics:** values carry units, domain meaning, validation limits and provenance.
- **Mutation:** command preconditions, atomicity, idempotency where applicable, error reporting and event emission are defined.
- **Projection:** UI updates from authoritative application/read-model events; stale views are detectable/recoverable.
- **Persistence:** schema/version compatibility and round-trip preservation are explicit.
- **Diagnostics:** actionable message, severity, affected object(s), cause and remediation path.
- **Navigation:** engineer can move between SLD object, properties, terminals, instrument/signal, relay/control and study evidence without losing context.
- **Auditability:** source requirement, implementation location, observed behaviour, evidence and correction reference are recorded.
- **Usability:** common engineering actions are discoverable and do not require hidden knowledge of internal scene mechanics.

## 8. Required evidence record for every audited requirement

For each EJ-* row, add the following fields in the audit working copy (do not replace the requirement ID):

1. Status: NS / Verified / Partial / Failed / Blocked / N/A.
2. Engineer task and starting state.
3. Exact user action sequence.
4. Expected outcome.
5. Actual observed outcome.
6. UI entry point and affected workspace.
7. UI/controller/command/application/Core/projection/persistence code references.
8. Data model and relationship affected.
9. Validation, event and diagnostic behaviour.
10. Save/reopen or recovery result where applicable.
11. Evidence reference (file/line, screenshot, reproducible scenario or issue/PR/commit).
12. Defect severity and affected journey(s).
13. Correction scope, owner and dependency.
14. Re-audit result and authoritative `main` commit/PR reference.

A code reference alone is not functional proof. A screenshot alone is not proof of Core topology or persistence. Use both implementation tracing and observable task evidence where the claim requires both.

## 9. Acceptance scenarios

| Scenario ID | End-to-end scenario | Pass condition |
|---|---|---|
| EJ-ACC-001 | Create the reference project and establish its voltage-level architecture | Project and design basis are saved and reproducible |
| EJ-ACC-002 | Build an incoming transformer and 11 kV bus arrangement | SLD and Core model agree; terminal topology validates |
| EJ-ACC-003 | Connect bus → breaker → bus and add outgoing feeders | Breaker is electrically in series; no unintended bypass or false direct connection |
| EJ-ACC-004 | Add representative transformer and motor loads | Equipment properties are valid and study-ready |
| EJ-ACC-005 | Insert CT and PT/CVT and connect measurement consumers | Correct primary topology and traceable secondary measurement paths |
| EJ-ACC-006 | Configure relay and trip a breaker in a defined protection scenario | Sensing, decision, trip command and breaker response are traceable |
| EJ-ACC-007 | Configure a motor control permissive/interlock and feedback loop | Command and feedback chain is inspectable and behaves as specified |
| EJ-ACC-008 | Run supported power-flow and short-circuit cases | Diagnostics and results are tied to the exact model revision/case |
| EJ-ACC-009 | Run supported dynamic/protection analyses | Required model dependencies are explicit; results are traceable |
| EJ-ACC-010 | Save, close and reopen the project | All relevant identities, topology, layout and associations survive |
| EJ-ACC-011 | Trigger an invalid connection or incomplete study input | Actionable error; no corrupt or partial state |
| EJ-ACC-012 | Prepare reviewer handover | Completeness, assumptions, deviations, revision and evidence are available |

## 10. Audit execution sequence and gates

The audit must be performed in this order:

1. **Baseline the project workflow:** confirm project creation, design basis, package and revision semantics.
2. **Trace the electrical backbone:** SLD authoring, equipment identity, terminals, bus/breaker/bus topology and feeder connectivity.
3. **Trace equipment data:** property editing, units, validation, model readiness and libraries.
4. **Trace instrumentation:** CT series insertion, PT/CVT shunt insertion, measurement channels and signal tracing.
5. **Trace protection:** instrument inputs, relay decisions, trip path and breaker response.
6. **Trace control:** command, permissive, interlock, feedback and failure response.
7. **Trace studies:** case setup, prerequisites, execution, diagnostics and results.
8. **Trace persistence and handover:** save/reopen, undo/redo, revision and reviewer evidence.
9. **Consolidate findings:** map every defect to requirement IDs and all affected journeys.
10. **Only then resume focused Inspector/property-editor auditing**, now as one dependency within the equipment-engineering journey rather than an isolated audit.

### Gate rules

- Do not start the next isolated Inspector audit while the journey baseline and electrical backbone trace are unestablished.
- Do not mark a requirement Verified solely because a class, widget, menu item or test exists.
- Do not classify an unimplemented future capability as a regression; distinguish current product scope, planned capability and confirmed defect.
- Do not treat an audit comment, issue closure or merged PR title as proof of functional completion.
- Corrections must follow the authoritative repository discipline: fetch → audit → reconcile → correct → check → freeze; merge only reconciled work into `main`; close an issue only after its correction is actually present in `main`.
- Keep thermal modelling deferred.
- This register is research/baseline work. It does not authorize broad architecture migration or unrequested implementation.

## 11. Priority and dependency model

**P0 — Engineering backbone:** project identity, SLD equipment/symbol separation, terminal semantics, bus-breaker-bus connectivity, feeder topology, model validation, save/reopen.

**P1 — Engineering completeness:** equipment data, cables/lines, CT/PT/CVT, measurement wiring, relay inputs, trip paths, control commands/feedback.

**P2 — Analysis and handover:** study setup, result provenance, diagnostics, comparison/reporting, completeness and handover.

Dependencies must be respected: studies cannot be accepted independently of valid network data; relay inputs cannot be accepted independently of instrument/signal paths; trip behaviour cannot be accepted independently of breaker association and command semantics.

## 12. Deferred / out of scope for this baseline

- Thermal modelling and conductor temperature/gradient calculations.
- Claiming ETAP feature parity.
- Replacing the frozen V2 architecture or authorising V3 implementation.
- Broad code changes, issue closures, PR merges, CI or test execution as part of authoring this register.
- Treating all illustrative reference-project data as approved plant design data.

## 13. Immediate next action

Start with **J00–J04 (project initiation through electrical connectivity)** and build an evidence-backed trace of one continuous engineer task. Record each requirement's actual state before drafting a consolidated correction plan. Instrumentation, protection, control, studies and persistence follow in dependency order. Inspector auditing resumes only when the register's equipment-engineering and end-to-end context is established.

---

**Register control:** EJ-FTR-001 / 8I-21  
**Baseline state:** Formalised; functional verification not yet performed  
**Next review:** After the J00–J04 evidence pass
