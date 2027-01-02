# GridForge Physical Engineering, CAD, Panel Design, Routing and BOQ — V2/V3 Disposition

**Assessment date:** 2027-01-02  
**Reference:** User-supplied `Pasted text(2).txt` (physical engineering and BOQ extension proposal).  
**Baseline:** PR #2022 continuation branch, `balance/engineering-workbench-continuation-2026-12-25`.  
**Authority:** Subordinate to the frozen Core/Application/UI architecture, the V2 SAD V5/V6 reconciliations, and the existing CAD-01/CAD-02/CAD-03 source contracts.  
**Assessment type:** Static source and proposal review only.

## 1. Executive disposition

The proposal identifies a valuable product direction: connect electrical design deliverables to physical installation engineering and quantity take-off. Its four capability groups are:
1. DXF/DWG exchange and civil-floorplan underlays.
2. 2D/3D panel and substation spatial layout with clearance checking.
3. Physical cable-tray/trench/gantry routing, tray fill and cable installation checks.
4. Equipment/cable/accessory bill of quantities.

**Do not adopt the supplied `spatial_boq_engine.py` as production code or adopt its data model literally.** It is a compact illustrative prototype, not a validated engineering implementation. It conflates electrical connectivity, physical installation routing, drawing geometry and procurement quantities; it also contains algorithmic and quantity-calculation defects described below.

**V2 disposition:** complete a dependable 2D Electrical CAD and Panel Design foundation; finish the existing Drawing Register/export/import/revision workflows; deliver auditable schedules and a bounded, rule-driven engineering quantity take-off from explicit equipment and cable schedules. Do not require 3D routing to produce V2 cable lengths or BOQ.

**V3 disposition:** carry forward full 3D substation/room modelling, parametric 3D cubicles, obstacle-aware cable-tray/trench/gantry routing, tray fill and installation-condition thermal coordination, route-derived cable lengths, and advanced procurement/tender BOQ automation. These are separate physical-engineering capabilities, not prerequisites for V2 electrical network studies.

No feature in this proposal is considered implemented merely because the prototype contains a class or function.

## 2. Existing GridForge source and architecture evidence

The following existing contracts should be extended rather than duplicated:

- `core/model/cable.py` defines the electrical two-terminal Cable branch and its electrical length/impedance relationships. Its `length_km` contributes directly to electrical resistance/reactance calculations. A future physical route length must therefore be a separate, provenance-bearing installation quantity; dragging a panel or changing a tray route must not silently rewrite electrical model parameters.
- `core/model/physical_conductor_construction.py` defines installed internal conductor paths within equipment. It is not a plant-wide cable tray or spatial routing graph.
- `core/model/instrument_wiring.py` defines physical instrumentation cable assemblies, cable cores and terminal references, and explicitly excludes canvas geometry and Qt objects. Reuse its domain separation and stable terminal identity principles; do not overload instrumentation wiring as the universal power-cable routing model.
- `core/persistence/project_package.py` defines the canonical `.gridforge` package with `manifest.json` and `project.json`. Keep this package format. Do not introduce the prototype's relational `spatial_panel_3d` / `cable_tray_segment` tables as a second persistence authority.
- Existing CAD-01/02/03 work provides detached Application-derived DrawingPlan snapshots, explicit coordinate-transform provenance, reviewed symbol definitions/terminal anchors, multi-page sheet metadata, scale/viewport validation, export journals/recovery, Drawing Register identity/persistence/commands and DWG export workflow foundations. The Drawing Manager and CAD acceptance remain incomplete. Reuse these exact contracts.
- `ui/canvas/coordinate_system.py` and the SLD presentation stack own drawing-space transforms and visual geometry. SLD symbol coordinates are not plant-world coordinates and never establish electrical connectivity.
- Existing Application lifecycle, command/transaction, revision, read-model, event and persistence services remain the only authorities for mutation, project scope, history and durable state.

Scoped source review did not establish a complete 2D Panel Design workspace, 3D panel/substation spatial model, plant-wide tray-routing engine, route-derived cable schedule, tray-fill/IEC 60287 coordination workflow or complete BOQ engine. This is a scoped finding, not a claim that no related primitive exists anywhere in the repository.

## 3. V2 implementation scope

### 3.1 Electrical CAD — complete the existing bounded foundation

V2 should finish:
- Application-owned Drawing Register read projection, workspace navigation and lifecycle.
- Multi-page drawing authoring/revision lifecycle and exact project/document/revision provenance.
- Approved DXF import as a detached, validated drawing/underlay plan; explicit units, coordinate frame, transform, layer mapping and supported-entity policy.
- DXF export from canonical DrawingPlan snapshots. DWG conversion remains an optional, explicitly configured ODA bridge; absent executable/configuration/approved symbol profile means fail closed.
- Source-file provenance, hash/size, schema/profile, drawing status and revision linkage. Import must not mutate Core topology automatically.
- Civil floorplans may be used as locked, read-only underlays after explicit coordinate registration. They remain external drawing geometry, not equipment or connectivity.
- Controlled title blocks, layers, symbols, annotation, scale, sheet extents, print/export and revision comparison, reusing CAD-01/02/03.

Do not claim full bidirectional AutoCAD fidelity in V2. Unsupported entities, blocks, xrefs, proxies, dynamic blocks and external references must be preserved as source artifacts or explicitly reported unsupported; do not silently discard them or synthesize engineering objects.

### 3.2 Panel Design — bounded 2D engineering baseline

V2 should provide a distinct Panel Design workspace with:
- Panel/cubicle identity, panel family/type, dimensions, compartments/sections, mounting and declared gland-plate/entry configuration.
- Explicit equipment-instance placement and association to canonical electrical equipment identities; panel layout objects are not duplicate Core equipment.
- 2D GA, front elevation and approved arrangement views with layers, dimensions, tags and revision-controlled drawing outputs.
- Configurable clearance/working-space rules selected by jurisdiction, standard edition, equipment class, access direction and installation context. Missing or ambiguous rule inputs produce diagnostics; no universal hard-coded 1000/1200/1500 mm rule.
- Physical collision detection separated from maintenance/access-zone overlap warnings. Orientation, access side, doors, withdrawable equipment, adjacent walls and obstacles must be represented.
- Save/reopen, undo/redo, project clone/fork, revision comparison and Drawing Register integration through existing Application/persistence ownership.

The 2D baseline must not pretend to be a 3D collision model or a standards-compliance certificate. Exact rule sources, edition, applicability and engineering approval must be recorded.

### 3.3 V2 schedules and bounded quantity take-off

V2 should complete explicit equipment, cable-core, termination and instrumentation schedules and provide a traceable quantity take-off (QTO) for declared data:
- Equipment/panel quantities from approved equipment and panel schedules.
- Cable quantities from engineer-declared cable runs and declared installation lengths/allowances; electrical model length and installed route length remain distinct.
- Terminations/accessories from typed cable construction, core count, conductor material, termination type and end-connection schedule.
- Tray/conduit quantities only where explicitly designed/measured in the 2D layout; do not invent route lengths from SLD geometry.
- Rule-set identity/version, units, source record IDs, project/drawing revision, quantity formula, allowance, rounding, exclusions and warnings in every exported workbook/report.
- Export to XLSX/CSV using the existing report/export ownership and project revision fencing.

V2 output is an **engineering QTO**, not automatically a tender-ready procurement package. Prices, approved makes, commercial terms, wastage policy, tax, procurement substitutions and contractual tender templates require separately governed inputs.

## 4. V3 carry-forward scope

- Full 3D substation, switchyard, control-room and plant spatial model with registered civil/architectural references.
- Parametric 3D switchgear cubicles and panel assemblies, compartments, busbar chambers, gland plates, doors, withdrawable units and maintainability/access envelopes.
- 3D tray, trench, duct-bank and overhead gantry network authoring with elevations, bends, tees, risers, drops, supports and physical segment identity.
- Multi-constraint cable routing: voltage class, cable family, segregation, fire zones, tray/trench suitability, bend radius, pull tension, fill, spare capacity, access, obstacles, elevation, route preference and engineer overrides.
- Route-derived installed cable length, slack/termination allowances, cable grouping and traceable route revisions.
- Tray fill assessment based on actual tray geometry and cable dimensions, with explicit project/standard policy. Thermal ampacity/derating must use a validated installation-condition model; fill percentage alone is not an IEC 60287 derating calculation.
- 3D collision/clearance and maintainability audits with jurisdiction/standard-edition provenance.
- Synchronized 2D/3D views and cable highlighting linked by stable equipment/cable/route identities.
- Advanced material take-off and tender/procurement BOQ generation from approved schedules, 3D routes, installation rules and commercial catalogues.

V3 remains subject to a separate architecture/design review, reference datasets, standards applicability review and engineering acceptance before any calculation is treated as authoritative.

## 5. Required architecture and data boundaries

| Concern | Authoritative owner | Required boundary |
|---|---|---|
| Electrical equipment, terminals, network topology and electrical cable parameters | Core | Remain independent of Qt, drawing entities and 3D scene objects. |
| Physical panel arrangement, cubicle composition and plant spatial placements | A dedicated physical-layout domain contract, introduced only after V2 schema design | Stable references to Core equipment; owns physical dimensions, orientation, compartment and installation context. It must not create a second equipment identity. |
| Physical cable route and tray/trench network | A dedicated installation-routing domain contract | Explicit cable identity, endpoint terminal references, route-segment identity and revision/provenance. Not inferred from SLD coordinates or From_Asset/To_Asset alone. |
| Drawing entities, coordinate transforms and imported underlays | CAD/Drawing domain and DrawingPlan | Owns drawing-space coordinates, units, layers, extents and source-file provenance. Drawing geometry never becomes electrical connectivity. |
| Commands, validation, transactions, revisions, events and project lifecycle | Application | All mutations and publication use canonical Application services and transaction/history semantics. |
| 2D/3D rendering, interaction, selection and viewport synchronization | UI | Presentation-only projection. Qt/VTK/OpenCascade/PyVista objects never cross into Core. |
| QTO/BOQ | Application read/projection and export workflow over authoritative schedules | Each quantity must be reproducible from identified inputs and a versioned calculation rule. No independent shadow database. |

Keep the canonical `.gridforge` ZIP package. Extend `project.json` only through versioned, backward-compatible schema migrations after the physical-layout and routing aggregates are designed. Do not introduce external relational tables as the product's second source of truth.

Keep drawing-space units/transforms, physical installation units and electrical units explicitly typed and distinct. Do not apply one universal world-millimetre coordinate system to every engineering domain.

## 6. Supplied prototype — static defects and missing engineering contracts

### 6.1 A* route cost is accumulated incorrectly

The queue's `cost` starts as zero, but each pushed entry stores `cost + segment_length + heuristic`. On the next iteration that stored value is reused as though it were the accumulated path length, and another heuristic is added. The returned `routed_length_m` therefore is not the sum of route-edge lengths. Maintain separate `g_score` (actual path length) and `f_score` (priority) values; return only the reconstructed edge-length sum.

### 6.2 Tray identity/capacity accounting is not segment-safe

- `add_tray_segment()` resets capacity and used area for a tray ID every time another segment is added with that same tray ID.
- Fill is accumulated by tray ID rather than by physical segment, so one long tray made of multiple graph edges cannot be checked per segment.
- Repeated route calls add fill again without an idempotent cable/route assignment identity; rerouting or recomputing can double-count.
- Route failure/replace/remove operations have no atomic capacity rollback or recomputation contract.

A V3 implementation needs stable physical segment IDs, explicit tray-run identity, route assignment identity and deterministic recomputation from the active cable set.

### 6.3 Routing constraints are absent

The prototype edge stores only neighbor, Euclidean distance and tray ID. It does not represent voltage class, cable type, segregation, fire compartment, tray suitability, bend radius, pull limits, occupancy policy, obstacles, clearance, route direction or engineering approval. It cannot substantiate the claim “shortest valid path matching voltage class.” The heuristic/graph must be subordinate to an explicit, validated route-eligibility policy.

### 6.4 Fill percentage is not cable ampacity derating

A fixed 45% tray capacity and a generic 40–50% warning are not universal standards rules. Cable fill and cable thermal rating are separate calculations. IEC 60287 ampacity/derating requires declared cable construction and installation/environmental conditions and a validated calculation method. Do not feed a fill-only factor back into the electrical solver.

### 6.5 Panel clearance test conflates physical collision with access zones

The AABB test treats the panel footprint plus front/rear clearances as one collision rectangle. It can report a collision where two physical enclosures do not overlap but their access envelopes do. It also ignores orientation, side access, doors, obstacles, room boundaries, equipment-specific rules and rule provenance. Separate physical-solid collision, access/maintenance-envelope overlap and standards-rule compliance.

### 6.6 DXF export is not the advertised full export

The function named `export_sld_and_ga_to_dxf()` draws panel footprints, one front-clearance polygon and a 2D projection of tray edges. It does not export an SLD, Control schematics, editable ATTRIB blocks or a full GA. The `drawn_trays` set is keyed by tray ID, so only the first encountered edge for a multi-edge tray ID is drawn. Z/elevation is discarded in the 2D output. No DXF import/underlay parser is implemented.

### 6.7 BOQ calculations are incomplete and hard-coded

- The 5% cable allowance, 1 tie per metre and generic panel accessory assumptions are hard-coded rather than rule-set inputs.
- Cleat spacing described in the proposal is not implemented by the code.
- The code does not calculate tray straight lengths, bends, tees, supports, earthing strips/tags or the promised full switchgear component schedule.
- It assumes generic gland and lug rules without validating cable construction, armour, core type, conductor material, terminal compatibility, earth cores, gland plate or termination design.
- It labels cable output as 1.1 kV XLPE armoured regardless of the source cable schedule's voltage class/construction.
- A list of panels and cable rows is not enough to generate a tender-ready BOQ without an approved equipment bill, accessories policy, catalogues and commercial/tender assumptions.

Every QTO line must expose its formula, input records, rule version, unit, allowance and exclusions. Missing inputs must remain unresolved, not be replaced by plausible defaults.

## 7. Migration and implementation order

1. Finish existing CAD-01/02/03 Drawing Register, import/export, multi-page and revision lifecycle without creating a parallel CAD authority.
2. Define the V2 Panel Design 2D aggregate and its Application commands/read model/persistence migration; associate panel instances with canonical Core equipment references.
3. Implement typed clearance rule selection and distinct collision/access-zone diagnostics.
4. Complete equipment/cable/instrument schedules and the V2 QTO rule model/export.
5. Keep 3D spatial layout and route graph as a separately versioned V3 design; reuse V2 stable identities and explicit physical terminal references.
6. Add V3 routing and fill/thermal coordination only after reference geometries, installation rules, cable datasets and validated algorithms exist.
7. Promote no item to accepted until authorized persistence, GUI, CAD interoperability and engineering acceptance evidence is recorded.

## 8. Verification boundary

This assessment used static source fetch-back and the supplied text only. No source code was changed by this assessment; no tests, imports, compilation, CI/workflows, startup, runtime, GUI, ODA conversion, CAD interoperability, numerical routing, standards compliance or engineering acceptance were run. All proposed facilities remain NOT IMPLEMENTED or PARTIAL according to their existing register evidence; this document allocates scope and records prototype defects only.
