# GridForge V2 — Cross-Workspace Equipment Terminal Availability Study

**Date:** 2026-12-28  
**Status:** SOURCE STUDY — PARTIAL; DESIGN REQUIREMENT RECORDED  
**Scope:** Equipment insertion, canonical terminal contracts, Power/SLD, Control and Instrumentation workspace projections.  
**Restrictions:** No production code changes; no tests, imports, compilation, CI, startup, runtime, GUI or numerical checks.

## 1. Newly confirmed product requirement

When an equipment instance is created or inserted, every declared interface it owns must become available automatically in the applicable engineering workspaces:

- Power (SLD): power-domain terminals and electrical connection endpoints.
- Control: control-domain terminals, signal inputs/outputs and other declared control interfaces.
- Instrumentation: measurement/instrument interfaces, source-terminal references, secondary terminals and applicable physical terminal-block points.

The equipment is one canonical Core instance. Workspaces must not create duplicate equipment or independently invent terminal definitions. Each workspace receives a typed projection of the relevant interfaces and can use those interfaces for subsequent engineering work.

Terminal identities must remain stable across workspace projections. Human-readable numbering/designation is generated deterministically and may be workspace/convention-specific; it must not be used as the canonical identity.

## 2. Source evidence

### 2.1 Equipment terminal contract

- `ui/equipment/equipment_definition.py` declares an equipment type's `terminal_names`, validates uniqueness, and requires the CreationDefinition terminal requirements to match exactly.
- `ui/equipment/terminal_contract.py` reconciles EquipmentDefinition roles, CreationDefinition requirements, SymbolDefinition anchors and (when supplied) Core Terminal.role values. It explicitly does not own Core identity.
- `ui/equipment/equipment_factory.py` constructs UI-side EquipmentTerminal values from the declared roles and symbol anchors. The presentation identity is currently derived as `{equipment_id}:{terminal_name}`.
- `ui/tools/model_placement_tool.py` consumes CreationDefinition terminal requirements during placement/acquisition.

This establishes a cross-layer role contract for the currently declared terminals. The inspected contract does not yet establish a complete general-purpose interface taxonomy covering power, control, instrumentation, communications, signal direction, electrical domain, phase, voltage/current signal type, or workspace visibility.

### 2.2 Canonical cross-workspace identities

- `ENGINEERING_WORKBENCH_INTEGRATION_PLAN.md` defines equipment identity as canonical equipment ID, electrical terminal identity as equipment ID plus terminal role, and measurement identity as canonical MeasurementChannel identity plus explicit source mapping.
- The same plan says other disciplines must not create a second breaker, transformer, bus, CT or PT merely to represent it in their workspace.
- `core/application/instrumentation_wiring_endpoint_resolver.py` requires a MeasurementChannel to carry an explicit physical source equipment identity and canonical source-terminal reference. It validates equipment ownership, terminal role and declared equipment type; it does not infer source identity from labels.
- `ui/instrumentation_wiring_provenance.py` renders terminal provenance as equipment ID, role, designation and optional terminal-point identity.

### 2.3 Instrumentation projection already present

- `ui/sld/instrumentation_wiring_projection.py` builds a detached physical-wiring projection for an SLD document.
- It resolves carrier terminal paths against existing SLD nodes by canonical equipment ID and role. Missing or ambiguous equipment representations produce diagnostics rather than guessed geometry.
- It projects terminal-block points with terminal number, designation, side and optional manufacturer designation.
- The module states that the projection creates no electrical connectivity; the document owns only node references and route presentation.

This is evidence of an existing instrumentation-to-SLD projection path, not proof that every newly inserted equipment interface is automatically published into dedicated Control and Instrumentation canvases.

### 2.4 Control workspace contract

- `ENGINEERING_WORKBENCH_INTEGRATION_PLAN.md` requires Control to consume canonical equipment and MeasurementChannel identities and bind outputs to canonical equipment/action identities.
- `audit/CONTROL_WORKBENCH_COMPLETION_REGISTER.md` records source mapping and diagnostic provenance, including equipment terminal endpoint offers for protection measurement binding.
- The inspected evidence supports canonical identity consumption and signal mapping. It does not prove automatic discovery and rendering of all newly inserted equipment terminals in the Control canvas.

### 2.5 Equipment insertion path

- `core/README.md` documents the existing-equipment insertion flow as UI intent → `InsertEquipmentIntoConnectionCommand` → Application/CommandManager → `ElectricalInsertionService` → one transaction → Core terminal/topology mutation → canonical SLD binding → semantic events/read models → projection.
- This is the correct transaction boundary for adding cross-workspace interface publication. The actual handler/service, emitted event payloads, and Control/Instrumentation canvas subscribers still require a detailed trace in the insertion study.

## 3. Required target contract

Each canonical equipment instance must expose an immutable, typed interface inventory. At minimum each interface declaration needs:

- canonical equipment ID and stable terminal/interface role;
- interface identity and interface domain: POWER, CONTROL, INSTRUMENTATION, COMMUNICATION or another explicitly supported domain;
- direction/cardinality and permitted connection kinds;
- signal/electrical type, phase and units where applicable;
- source/measurement association where applicable;
- optional physical terminal-point association;
- workspace projection eligibility;
- deterministic default designation/numbering policy and naming scope.

The precise schema must be reconciled with existing Core Terminal, CreationDefinition, MeasurementChannel and InstrumentWiringInventory models. Do not add a parallel terminal registry or duplicate authority.

## 4. Required insertion and publication sequence

1. Resolve the selected equipment type and its complete typed interface contract before mutation.
2. Validate that every declared interface is compatible with the insertion location and intended operation.
3. In one Application-owned transaction, split/rebind the existing electrical connection, create the canonical equipment and terminals, preserve endpoint/connection lineage, and create the SLD binding.
4. Allocate stable identities and deterministic default designations without relying on canvas coordinates or item order.
5. Publish a single successful semantic equipment/interface change event containing canonical identities and revision scope.
6. Refresh Power/SLD, Control and Instrumentation projections independently from Application read models. Each canvas filters by interface domain and its own discipline contract.
7. Keep unresolved, uncommissioned or incomplete interfaces visible with explicit state and diagnostics; do not fabricate a connected endpoint or valid MeasurementChannel.
8. Undo/redo and save/reopen must restore the same identities and designations. Failed insertion must roll back equipment, terminals, connection split, SLD binding and designation allocation together.

## 5. Numbering and identification rules

- Canonical identity: stable equipment ID + semantic interface/terminal role (and a typed terminal-point identity where the domain requires one).
- Default label: generated from the equipment tag, terminal role and discipline convention; label is not identity.
- Numbering scope must be explicit: per equipment, terminal block, instrument, panel, cable/core or project as applicable. A single global incrementing counter is not acceptable.
- Deterministic allocation must be transaction-safe, collision-checked and reproducible after undo/redo and reload.
- Manual designation changes must preserve canonical endpoint references and be validated for uniqueness only within the correct naming scope.
- Do not assume all terminal roles are numeric; preserve manufacturer designations and engineering labels such as P1/P2, S1/S2, A1/A2, 13/14, X1:1 or phase/neutral/earth identifiers as typed data.

## 6. Workspace projection rules

| Workspace | Automatically expose | Must not expose as |
|---|---|---|
| Power / SLD | Power terminals, bus attachments, electrical connection endpoints and power-side instrument interfaces | Control signal pins or unqualified instrumentation terminal-block points |
| Control | Control I/O, command/status interfaces and eligible signal endpoints with direction/type | Power connectivity or a duplicate equipment object |
| Instrumentation | Measurement source terminals, CT/PT secondary interfaces, sensor/acquisition interfaces, terminal blocks/points and physical wiring paths | A synthetic MeasurementChannel or assumed physical continuity |

A terminal may legitimately appear in more than one workspace only when its typed contract explicitly declares that cross-discipline use. Each projection must retain the same canonical source identity.

## 7. Acceptance gates

- Inserting a multi-interface device publishes all applicable interfaces without manual re-creation.
- Each canvas displays only the correct typed subset and shows consistent equipment tag/identity.
- Terminal labels are deterministic, collision-safe and stable across save/reopen and undo/redo.
- A label edit does not change endpoint identity or break bindings.
- CT/PT primary and secondary terminals remain electrically and semantically distinct.
- MeasurementChannel source identity must match the canonical equipment and terminal role; no channel is fabricated by terminal visibility alone.
- Control input/output direction and signal type are validated before connection.
- Failed or ambiguous projection is surfaced as a diagnostic, never resolved by nearest geometry or guessed label.
- Equipment insertion, connection splitting, SLD binding and interface publication are atomic.
- Cross-workspace selection/navigation resolves the same canonical equipment/interface identity.

## 8. Open source-trace items

1. Trace `InsertEquipmentIntoConnectionCommand` and `ElectricalInsertionService` on the active branch, including transaction inverses and event publication.
2. Identify the exact Control canvas read model and the path that supplies available equipment terminals/interfaces.
3. Identify the Instrumentation workspace canvas/Explorer contract separately from the existing SLD physical-wiring projection.
4. Trace terminal-block point allocation and naming-scope uniqueness.
5. Establish whether terminal numbering is already assigned in Core/Inventory services or only edited as presentation metadata.
6. Confirm activation/reload reconstructs every workspace projection from the same canonical read models.
7. Reconcile interface-domain typing with existing Core terminal roles and CreationDefinition without breaking existing equipment definitions.

## 9. Conclusion

The repository already has important foundations: canonical equipment/terminal roles, semantic endpoint identity, MeasurementChannel source references, physical instrumentation terminal-point numbering, and a documented transactional insertion path. However, the evidence inspected does not yet establish the requested end-to-end automatic availability across all three canvases.

The requirement is therefore recorded as a cross-workspace insertion contract and must be included in the next equipment-insertion study. Source status remains PARTIAL; no production implementation or runtime acceptance is claimed.
