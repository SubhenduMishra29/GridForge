# GridForge V2 — Equipment Insertion to Cross-Workspace Terminal Projection Trace

**Date:** 2026-12-28  
**Status:** SOURCE TRACE — PARTIAL; AUTOMATIC CROSS-WORKSPACE TERMINAL AVAILABILITY NOT ESTABLISHED  
**Related:** `audit/SLD_CROSS_WORKSPACE_EQUIPMENT_TERMINAL_AVAILABILITY_STUDY_2026-12-28.md`  
**Restrictions:** Source-only. No production changes, tests, imports, compilation, CI, startup, runtime, GUI or numerical checks.

## 1. Command boundary

`core/application/commands/insertion_commands.py` defines immutable `InsertEquipmentIntoConnectionCommand`. Its payload contains:

- selected Core Simple Wire connection ID;
- equipment type and optional equipment ID;
- insertion coordinates/orientation;
- engineering creation parameters;
- ordered two-terminal insertion mapping;
- optional symbol terminal anchors;
- exact SLD route/presentation snapshot.

It does not contain a typed inventory of all power, control, instrumentation or communication interfaces, nor a terminal designation/numbering policy.

## 2. ElectricalInsertionService transaction

`core/application/services/electrical_insertion_service.py` is the canonical Application service. It:

1. Requires an active Core Network and a supported insertion contract.
2. Rejects PT/CVT primary series insertion and directs these to the explicit shunt attachment workflow.
3. Resolves the original Simple Wire and exact endpoint identities.
4. Reserves deterministic replacement IDs `<connection>-A` and `<connection>-B`.
5. Validates equipment type, required primary roles, existing equipment state, terminal mapping, creation fields, insertion coordinates, route snapshot and terminal anchors.
6. Uses the canonical equipment creation command for a new instance; existing-equipment insertion reuses the registered Core instance and rejects already-connected/occupied instances.
7. Uses canonical `DisconnectTerminalCommand` and `ConnectTerminalCommand` for terminal state changes, including stacked CT primary handling.
8. Verifies terminal ownership and endpoint consistency, and explicitly keeps CT/PT/CVT secondary terminals outside the primary insertion mutation.
9. Removes the original Simple Wire and creates two replacement Simple Wires using canonical endpoint references.
10. Validates the resulting Network/connectivity before returning success.

The returned metadata includes equipment identity/type, terminal mapping, input/output endpoint mappings, original/replacement connection IDs, SLD node ID and replacement SLD connection IDs, insertion geometry and route metadata.

This establishes atomic primary-path electrical insertion and SLD reconciliation. It does not publish an explicit cross-workspace interface inventory.

## 3. SLD reconciliation and semantic events

`Application._coordinate_pre_commit()` receives the outer insertion result and calls `SLDService.reconcile_insertion()` using the exact connection/equipment/endpoint/replacement-route metadata and the same transaction. The SLD node and replacement SLD wire presentations are therefore reconciled at the outer command boundary, not created by a separate UI mutation.

After successful command history processing, the insertion event path publishes:

- `ElementCreated` (or `ElementRemoved` for undo);
- `TopologyChanged`;
- `NetworkChanged`;
- `SLDPresentationChanged`.

The event metadata preserves insertion identity, terminal mapping, endpoints and replacement connection lineage. The event does not explicitly carry the full canonical terminal inventory or typed interface classification.

## 4. Canonical terminal read model

`core/application/read_service.py` already provides a useful read-side foundation:

- `NetworkReadService.network()` builds detached `ElementReadModel` values from Core Network elements.
- `_to_read_model()` adds `terminal_inventory` to each element when terminals exist.
- `_terminal_inventory()` emits detached records with `terminal_id`, `terminal_role`, `endpoint_id`, and optional phase/conductor metadata.
- The records are sorted deterministically by role and terminal ID.

This inventory is suitable for projection discovery, but the current record shape does not classify each terminal as power, control, instrumentation or communication; it also does not provide direction, signal type, units, channel eligibility, terminal-block association or a display designation policy.

Canonical identity remains equipment ID plus semantic terminal role. The terminal ID is supporting identity, not a substitute for the canonical endpoint reference.

## 5. Control workspace consumer

`ui/events/control_update_coordinator.py` subscribes to the base `ApplicationEvent` type and refreshes the Control canvas from `Application.read_control()` only for its declared `_CONTROL_EVENTS` set.

That set includes Control component/connection/dependency/program/state/execution events, MeasurementChannel changes, InstrumentationWiring changes and project load/close. It does **not** include `ElementCreated`, `TopologyChanged`, `NetworkChanged` or `SLDPresentationChanged`.

Consequently, the source path inspected does not show an equipment insertion event refreshing the Control canvas or publishing newly inserted equipment terminals as Control pins. The Control canvas is projected from the Control read model, whose components and connections are Control program/FBD/Ladder objects. The separate physical equipment terminal inventory is not automatically materialized there by the inspected event path.

Existing explicit Control signal endpoint binding is a different workflow: `Application.add_control_signal_endpoint_binding()` atomically combines a Control signal mapping with a physical `SignalEndpointBinding`. It is explicit authoring, not automatic terminal publication from equipment insertion.

## 6. Instrumentation workspace / physical wiring consumer

`InstrumentationWiringService.read_model()` returns a detached project-scoped inventory containing cables, cores, panel wires, signals, signal bindings, endpoint bindings, terminal blocks, terminal points, accessories, CT secondary circuits and VT secondary circuits.

Its validation resolves every physical terminal reference against the exact Core equipment ID and terminal role. If a reference names a terminal-block point, the service requires the exact registered point ID, terminal number/designation and active terminal block. This correctly prevents guessed or dangling physical terminal references.

The service has a project-policy `allocate_tag()` mechanism for inventory record kinds such as cable, core, panel wire, signal, terminal block and accessory. It is not a general allocator for every newly created Core equipment terminal. Terminal-point records are separately owned by the instrumentation inventory and are not automatically synthesized from an equipment insertion.

`ui/sld/instrumentation_wiring_projection.py` projects existing physical carrier and terminal-block inventory into the SLD document. It explicitly creates no electrical connectivity. This is an SLD presentation of existing physical instrumentation wiring, not proof of automatic publication into a dedicated Instrumentation canvas when an equipment instance is inserted.

Application emits `InstrumentationWiringChanged` for instrumentation inventory replacement commands. Ordinary electrical insertion emits the insertion/Network/SLD events above, not an instrumentation inventory replacement event. Thus the inspected path does not establish automatic creation of instrumentation wiring records, terminal-block points or measurement channels on equipment insertion.

## 7. Findings

| Requirement | Source evidence | Status |
|---|---|---|
| Create one canonical equipment instance | Application creation command inside insertion transaction | PRESENT |
| Create canonical Core terminal roles | Equipment creation contracts and Core equipment models | PRESENT |
| Preserve terminal/connection endpoint identity | EndpointReference and canonical connection commands | PRESENT |
| Split original power connection atomically | ElectricalInsertionService transaction | PRESENT |
| Reconcile SLD node and replacement wires | Application pre-commit SLD reconciliation | PRESENT |
| Expose detached terminal inventory in Network read model | NetworkReadService terminal_inventory | PRESENT |
| Classify each terminal by workspace/interface domain | Not present in inspected terminal inventory contract | NOT ESTABLISHED |
| Refresh Control canvas on equipment insertion | ControlUpdateCoordinator excludes insertion/network events | NOT ESTABLISHED |
| Automatically expose equipment terminals as Control pins | Control read model is Control program/FBD/Ladder state; explicit signal binding is separate | NOT ESTABLISHED |
| Auto-create instrumentation terminal points/wiring on insertion | Instrumentation inventory is separate and has explicit records/commands | NOT ESTABLISHED |
| Deterministic general terminal designation allocation | Existing instrumentation tag allocator covers selected inventory record kinds only | PARTIAL |
| Preserve cross-workspace interface projections through undo/reload | Not established by this insertion/event trace | OPEN |

## 8. Design correction required before implementation

Do not add a second terminal registry and do not put workspace-specific UI objects into Core.

The next design increment should be:

1. Extend the canonical equipment terminal/interface contract with typed domain classification and explicit interface semantics. Reconcile it with existing Core terminal roles, CreationDefinition, MeasurementChannel and InstrumentationWiringInventory; do not duplicate their authorities.
2. Extend the detached Application equipment read model to expose the complete typed terminal/interface inventory and deterministic designation metadata.
3. Ensure successful insertion, ordinary equipment creation, equipment update and deletion produce a consistent equipment/interface change event after transaction success. The event should identify the changed equipment and revision/scope; projections should reread the authoritative read model rather than trust an event-carried stale object snapshot.
4. Add a Control projection consumer that refreshes on equipment/interface changes and offers only terminals declared as Control-capable. Logical Control pins and physical equipment terminals remain distinct typed objects connected by explicit mappings.
5. Add an Instrumentation projection consumer that refreshes from the canonical equipment/interface inventory plus the existing physical wiring inventory. Physical terminal blocks/points, cable cores and signal records must remain explicit physical records; do not fabricate them merely because an instrument exists.
6. Define deterministic, scope-aware designation allocation as a domain/Application operation with transaction-safe collision handling, undo/redo and persistence. Display tags remain editable labels, not terminal identities.
7. Preserve the existing SLD/Core insertion transaction and extend its atomic boundary only where genuinely required. Failed projection refresh must not roll back committed engineering state; it must retain a retryable projection error and reconcile from the read model.
8. Verify project activation and save/reopen rebuild all three projections from canonical state, including insertion undo/redo and equipment deletion.

## 9. Immediate next trace

Before implementation, trace ordinary `ModelPlacementTool` creation (not only wire insertion), the canonical CreationDefinition/terminal contract, the Control read model and physical Instrumentation inventory lifecycle. This determines whether the cross-workspace gap affects every equipment creation path or only insertion and prevents a partial fix limited to breakers/CT/PT.

**Conclusion:** Core terminal identity and transactional insertion are present. Automatic Power/SLD, Control and Instrumentation terminal availability is not yet proven; source evidence identifies a concrete missing bridge between canonical terminal inventory and the Control/Instrumentation projection refresh/discovery paths. No production changes or runtime acceptance are claimed.
