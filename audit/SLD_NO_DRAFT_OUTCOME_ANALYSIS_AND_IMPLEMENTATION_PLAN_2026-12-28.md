# GridForge V2 — No-Draft SLD Outcome Analysis and Implementation Plan

**Date:** 2026-12-28  
**Status:** DESIGN RECONCILIATION AND IMPLEMENTATION PLAN — NOT IMPLEMENTED  
**Parent decision:** One persistent SLD document and one authoring lifecycle; eliminate the separate Draft SLD lifecycle.  
**Scope:** Consolidate the recorded drawing, placement, Inspector, terminal, wire, transform, persistence, insertion and cross-workspace findings into one dependency-ordered implementation programme.  
**Restrictions:** Planning/source analysis only. No production code changes, tests, imports, compilation, CI, startup, runtime, GUI or numerical checks.

## 1. Executive conclusion

The recorded studies support the product decision: engineers must create, configure, connect, save, close and reopen an SLD in any authoring state without a separate Draft SLD concept or a whole-drawing promotion gate.

The existing implementation is not a simple duplicate data store that can be deleted. DraftNetwork is currently a persistent authoring aggregate with responsibilities spanning equipment placement, engineering configuration, endpoint identity, authoring connections, validation, document/project/activation fencing, canvas projection, undo/redo, persistence, recovery and promotion. The UI currently composes a committed SLD projection with a DraftSLD projection. Project persistence writes the SLD presentations, Core Network and draft_networks independently.

Therefore the safe change is an ownership migration, not a deletion/refactor-by-renaming. The replacement must preserve authoring behavior and data first; only then can the old lifecycle be retired.

## 2. Reconciled architecture

### 2.1 Ownership rule

- **SLD document:** owns the durable drawing and the durable authoring aggregate for that drawing: authoring elements, semantic terminal/interface declarations, authoring connections, routes, layers, incomplete/validation state, stable authoring identities and optional Core bindings.
- **Application:** owns all mutation, validation orchestration, revision/scope fencing, transactions, undo/redo integration, semantic events, read models, promotion and Core reconciliation.
- **Core:** owns validated canonical equipment, physical terminals, electrical connectivity/topology, engineering model state, studies and results. It never imports UI, Qt, graphics items, symbol classes or scene geometry.
- **UI/SLD:** owns interaction, transient cursor/gesture previews, document presentation, snapping/hit testing and rendering. It reads the one document snapshot and Application/Core read models.

### 2.2 Important layering correction

The phrase “SLDDocument owns authoring state” is an ownership statement, not permission to move engineering authority into a Qt/UI model. The new authoring record types must be renderer-neutral, serializable, and independent of Qt, QGraphicsItem and SymbolBase. Application command/service code must mutate them through a document transaction boundary. Core must not import ui.sld. The implementation must settle the exact module location and import direction before adding fields to SLDDocument.

Recommended dependency direction:
- renderer-neutral SLD authoring contracts and document data types have no UI dependency;
- SLDDocument composes/hosts those types and the existing SLD presentation model;
- Application commands/services coordinate mutations and Core promotion;
- UI projections consume immutable/detached document read models.

Do not place CreationContext, CreationDraft, SymbolBase, Qt objects, callbacks or live registry instances into persisted document state. Persist stable identifiers and versioned plain data only.

### 2.3 One visual identity, two engineering states

A placed authoring element has one stable authoring_element_id and one sld_node_id. Before promotion it has no core_equipment_id. On promotion, Core equipment is created and core_equipment_id is bound on the same authoring element and visual node. Promotion must not create another symbol or treat a label as identity.

Likewise, an authoring connection has one stable authoring_connection_id and one SLD route/presentation record. If/when promoted, it gains an explicit Core connection binding. Route geometry never determines electrical incidence.

## 3. Findings reconciled across the studies

### 3.1 Foundations already present

- SLDDocument and SLDModel already persist node/connection presentation, layers and annotations.
- SLDController already routes many presentation mutations through Application commands and dirty-state handling.
- DraftNetwork is already scoped per SLD document and has identity/revision/snapshot fencing.
- DraftEquipment and DraftConnection already preserve a broad authoring payload and typed endpoint references.
- Existing terminal role contracts, endpoint identity adapters, snapping, ambiguity handling and route ownership rules provide reusable semantics.
- Core creation and insertion transactions already validate equipment/connectivity; insertion reconciles Core and SLD presentation in one outer transaction.
- Project persistence already separates presentations from Core Network, so the existing package can evolve without making drawing geometry electrical truth.

### 3.2 Gaps that must be closed

- SLDDocument has no authoring aggregate or authoring schema/version.
- DraftNetwork and DraftSLD are still separately persisted and restored.
- Canvas composition still combines SLDCanvasSnapshot and DraftSLDCanvasSnapshot.
- Placement and Inspector still issue Draft commands and use DraftNetwork as the persistent authoring source.
- Wire creation/reconnection, endpoint snapping, deletion, transforms, insertion, clipboard/branch replacement and detached study snapshots have DraftNetwork consumers.
- Existing Core-bound SLD presentation operations and authoring-only operations have different command paths; they must converge on one document snapshot without confusing presentation edits with electrical mutations.
- Equipment terminal read models lack a complete typed interface/domain contract; automatic Control and Instrumentation projection discovery is not established.
- Migration conflict policy, legacy compatibility window, recovery semantics and promotion undo/redo need explicit acceptance.

### 3.3 Design conflicts resolved by this plan

1. **Save versus promotion:** save always persists the SLD authoring document. Promotion is explicit and partial; it is not a save prerequisite.
2. **Incomplete work:** incomplete elements/connections are valid persisted authoring records, not invalid Core equipment.
3. **Geometry versus topology:** route/symbol geometry is presentation only. Electrical incidence comes only from typed endpoint references and Core connectivity.
4. **Terminal visibility versus physical wiring:** showing a typed terminal in Control or Instrumentation does not create a Control mapping, MeasurementChannel, cable, core, terminal-block point or physical continuity.
5. **Identity:** authoring identity remains stable across promotion; Core IDs are explicit bindings. Labels and generated designations are not endpoint identity.
6. **Projection failure:** a projection refresh failure after a committed transaction must be diagnosed and retryable; it must not pretend the Core transaction failed or roll back already committed engineering state.
7. **History:** document authoring mutations and Core promotion must participate in the Application transaction/history boundary; presentation-only changes must not silently invalidate electrical studies.

## 4. Canonical document contract to implement

The exact Python class names are implementation details; the persisted contract should have these logical sections:

- `schema_version`: independent SLD authoring schema version.
- `document_revision`: monotonically increasing document mutation revision.
- `presentation_revision`: changes to geometry, symbol presentation, routes, labels and layers.
- `engineering_revision`: changes to authoring parameters, terminal contracts, semantic connections, promotion bindings and other engineering-relevant intent.
- `elements[]`: stable authoring element ID, equipment type, display name/tag, creation contract reference/version, engineering parameter values, typed terminal/interface contract, validation state/provenance, optional Core equipment binding, SLD node binding.
- `connections[]`: stable authoring connection ID, typed source/target endpoint union, connection kind, route/presentation reference, validation state/provenance, optional Core connection binding.
- `migration_diagnostics[]`: actionable quarantined conflicts and source provenance; never silently discard ambiguous legacy content.

The schema must preserve unknown extension data where safe, distinguish missing/null/default values, validate finite geometry, reject duplicate IDs, and use explicit discriminated endpoint types. Derived diagnostics are recomputed on load; historical acknowledgements/provenance remain persisted separately.

Do not create a second terminal registry. Reconcile EquipmentDefinition, CreationDefinition, SymbolDefinition anchors, Core Terminal roles, MeasurementChannel source identity and InstrumentationWiringInventory into one typed interface contract/read model. Terminal anchor coordinates remain presentation data; semantic terminal roles remain endpoint identity.

## 5. Implementation sequence and dependency gates

### Phase 0 — Close the source baseline before coding

Complete the remaining source trace of ordinary ModelPlacementTool/CreationContext placement (not only insertion into a wire), including:
- CreationDefinition and registry resolution;
- preview-to-place boundary and exact command path;
- where DraftEquipment and SLDNode are created and whether creation is one or multiple transactions;
- terminal contract and endpoint mapping creation;
- Inspector hand-off;
- undo/redo, save/load and suspended tool/activation behavior;
- event publication and current projection refresh.

Also inventory every DraftNetwork/Draft command read/write consumer, including clipboard, project merge/branch replacement, recovery, studies and multi-document activation. Produce a consumer/dependency map and classify each dependency as persistent authoring, Core authority, presentation or transient interaction.

**Exit gate:** no unclassified DraftNetwork consumer and no unresolved source path for ordinary placement.

### Phase 1 — Freeze schema and identity invariants

Define:
- authoring element/connection IDs and SLD node/connection binding rules;
- endpoint union for authoring element terminal, Core equipment terminal, Bus attachment and junction;
- interface/terminal contract and version compatibility;
- one route owner and route-ownership semantics;
- layer ownership;
- revision domains and invalidation rules;
- validation state versus recomputable diagnostics;
- promotion provenance and inverse mapping;
- migration conflict/quarantine policy.

**Exit gate:** schema review proves all fields in the migration matrix have one owner and no duplicate mutable authority.

### Phase 2 — Build document-owned authoring aggregate and transactional API

Add renderer-neutral authoring records to the SLD document aggregate. Implement document-scoped Application commands/read models for:
- add/update/remove authoring element;
- set engineering parameters;
- create/update route/reconnect/remove authoring connection;
- validate document/elements/subgraphs;
- promote selected elements/subgraphs to Core.

Every command must carry document identity and expected revision, preflight all references, mutate atomically, provide an inverse, mark document dirty and publish a scoped semantic event. Do not expose mutable internal record objects to UI.

**Exit gate:** authoring mutations have one source of truth and transaction/history behavior; Core remains untouched for authoring-only edits.

### Phase 3 — Migrate the authoring user journeys

Migrate in this dependency order:
1. Tool Shelf / ModelPlacementTool and creation contract;
2. Inspector configuration and diagnostics;
3. terminal contract/read model, endpoint resolution and snapping;
4. wire create, route edit, reconnect and delete;
5. equipment movement, rotation/mirror/scale and route attachment refresh;
6. insertion into existing Core connections and SLD/Core reconciliation;
7. mixed selection, dependency-aware deletion, undo/redo;
8. clipboard, project merge/branch replacement, multi-document activation and detached study snapshots.

Keep mouse ghosts and unfinished gestures transient. The first placement action creates a durable SLD authoring element. Every subsequent edit updates that same element identity.

**Exit gate:** every engineer journey uses document-owned records; no UI workflow reads/writes DraftNetwork.

### Phase 4 — Single projection and cross-workspace read models

Replace composite committed-plus-draft canvas projection with one SLD document snapshot capable of rendering unpromoted authoring elements and Core-bound elements. Preserve semantic terminal anchors, ambiguity handling, spatial-index invalidation, route ownership and layer/visibility policy.

Separately enrich Application equipment/interface read models and consumers:
- Power/SLD exposes power-domain interfaces;
- Control exposes eligible physical Control I/O terminals as offers, distinct from logical Control pins and explicit mappings;
- Instrumentation exposes measurement and secondary interfaces alongside explicit physical wiring inventory;
- Protection and other workspaces consume only their typed declared interfaces.

Equipment creation, update, deletion, insertion and undo/redo must publish a consistent semantic interface-change event. Consumers reread authoritative read models. Do not synthesize MeasurementChannels, Control mappings, cable/core records or terminal-block points from visibility alone. Designation allocation must be scope-aware, deterministic, collision-safe and transactional.

**Exit gate:** projections show correct typed subsets from the same canonical equipment/interface identity and recover from event loss by read-model reconciliation.

### Phase 5 — Persistence, migration and recovery

Introduce versioned migration from legacy `draft_networks`/`draft_network` into each exact SLD document. Reconcile duplicate presentation records by stable IDs and explicit ownership rules. Preserve all values, unknown extensions, routes, terminal contracts, validation provenance and Core bindings.

Migration must:
- be deterministic and idempotent;
- fail closed on ambiguous identity or conflicting route/element records;
- quarantine conflicts with actionable diagnostics rather than dropping data;
- preserve immutable historical snapshots;
- support multiple SLD documents and project activation fencing;
- preserve undo/redo and recovery behavior;
- write the new single-document representation only after complete migration succeeds.

Keep a legacy reader for a defined compatibility window. New writes omit legacy draft keys only after acceptance; do not remove the reader in the same change as the first writer.

**Exit gate:** save-close-reopen, recovery, old-project load, repeated migration, multiple documents and history preserve identical authoring identities and content.

### Phase 6 — Retire Draft lifecycle

Only after all prior gates pass:
- remove DraftNetworkCollection from Application active state;
- remove Draft commands/handlers and DraftChanged event branches;
- remove DraftSLDProjection, DraftPresentationFactory and composite canvas snapshot;
- remove separate draft save/load/restore/recovery writes;
- remove stale draft naming and UI concepts;
- retain legacy import/migration support until compatibility expiry.

**Exit gate:** repository-wide consumer inventory confirms no active DraftNetwork/DraftSLD runtime dependency; old data remains readable through migration support.

## 6. Transaction and failure rules

- A document authoring command either applies completely or has no effect.
- A Core promotion transaction either creates Core equipment/connectivity and updates SLD Core bindings/endpoint mappings together, or leaves the authoring document unchanged.
- Failed designation allocation must roll back with the creating transaction.
- Projection refresh is downstream and retryable; it is not part of the committed Core mutation's success signal.
- Ambiguous endpoint mapping, duplicate IDs, incompatible terminal contracts, unknown layers and stale revisions fail closed.
- Reconciliation must distinguish projection-owned generated companions from engineer-owned presentation; never overwrite engineer-owned routes or symbols silently.
- Undo/redo restores identities and designations, not merely visually equivalent new objects.

## 7. Acceptance matrix

| Journey | Required evidence |
|---|---|
| New SLD / placement | One document; first placed item is durable; no Draft SLD gate |
| Incomplete equipment | Save/reopen preserves parameters, terminals, status and identity |
| Inspector | Edits same authoring element; stale revision rejected; undo restores exact values |
| Wiring | Typed endpoints only; route does not infer topology; reconnection preserves connection identity |
| Transform | Terminal anchors and routes track symbol transforms without identity changes |
| Insertion | Core split, equipment creation/reuse, SLD binding and endpoint lineage remain atomic |
| Promotion | Selected valid subgraph only; detached validation; one transaction; same SLD node retained |
| Persistence | Legacy and new formats load; new writes are single-document; migration idempotent |
| History/recovery | Undo/redo, crash recovery and project activation retain stable IDs |
| Cross-workspace | Power/Control/Instrumentation show correct typed interfaces; no fabricated mappings or physical records |
| Retirement | No active Draft runtime consumer; compatibility reader remains through migration window |

## 8. Implementation governance

- Work against the agreed integration branch and fetch current branch state before each implementation batch.
- One coherent phase per change set; do not mix schema migration, UI migration and lifecycle deletion in one large change.
- Update `Modification_Register.txt`, `WORKBENCH_FACILITY_REGISTER.md` and relevant task register at each phase boundary.
- Until separately authorized, maintain source-only restrictions: no tests, imports, compilation, lint, CI/workflows, startup, runtime, GUI or numerical checks.
- Do not mark a phase complete based only on code presence. Record source evidence and, when later authorized, separate static, automated and runtime acceptance.

## 9. Immediate next action

Perform Phase 0's ordinary placement trace and complete DraftNetwork consumer inventory, then freeze the schema/identity invariants. Do not begin by deleting DraftNetwork or by adding an unreviewed authoring dictionary to SLDDocument. The first production implementation batch should be the renderer-neutral document-owned authoring aggregate plus its Application transaction/read-model boundary; placement and Inspector then migrate onto that foundation.

**Current status:** decision accepted; architecture reconciled; implementation plan recorded; no production implementation started; no runtime acceptance claimed.


---

## 10. Phase 0 source trace — ordinary equipment placement (2026-12-28)

**Branch inspected:** `balance/engineering-workbench-continuation-2026-12-25`  
**Inspection type:** GitHub source fetch and static control-flow review only. No imports, tests, compilation, runtime or GUI checks were run.

### 10.1 Actual placement path confirmed

The current ordinary `ModelPlacementTool` path is:

`Palette / ToolManager → CreationContext / CreationDraft → snapped placement preview → ModelPlacementTool.place_creation_draft() → AddDraftEquipmentCommand → Application.execute() → DraftNetwork`

Source evidence:

- `ui/creation/creation_context.py`: `CreationDraft` is explicitly transient UI creation intent. It holds values, placement, orientation, acquired endpoints, preview state and validation state. `CreationContext` owns the active session.
- `ui/tools/model_placement_tool.py`: `place_creation_draft()` resolves the Application-owned trusted creation contract, collects terminal contract, engineering data, endpoint references, placement, presentation and command mapping metadata, then constructs `AddDraftEquipmentCommand`.
- The same method explicitly states that this command does not cross the DraftNetwork-to-Core boundary. It ends the transient interaction while the authoritative draft identity remains in `Application.draft_network`.
- `ui/core/tool_manager.py` and `ui/core/controller.py` expose and forward the `place_creation_draft()` action. Their current docstrings and call chain still name DraftNetwork as the persistence destination.
- `core/application/draft/handlers.py` prepares Core creation commands from DraftEquipment only during the later whole-network commit. It resolves endpoints, prepares all equipment commands before the first mutation, and carries presentation coordinates and deterministic SLD node IDs into commit metadata.

**Conclusion:** the first accepted ordinary placement is not a Core equipment creation and is not merely an SLDDocument node creation. It creates a persistent Application DraftEquipment record. The separate Commit Network action later creates Core equipment and reconciles SLD presentation. This is the central ordinary-placement migration seam.

### 10.2 Trusted creation contract is reusable

The current Application creation contract infrastructure is suitable for reuse:

- `core/application/creation.py` defines the Application-owned `CreationContractRegistry`, immutable `CreationCommitIntent` and `CreationCommandPreparer`.
- `Application.prepare_creation_command(intent)` resolves the trusted contract and prepares the canonical typed Core command.
- `ui/creation/command_factory.py` can build a `CreationCommitIntent` from `CreationDraft`, but it calls `validate_for_commit()`, which currently requires the initial endpoint conditions and treats wiring as a DraftNetwork graph responsibility.
- The creation contract validates command ID field, engineering parameter mapping, endpoint mapping, terminal requirements, and command field dispositions.

**Conclusion:** reuse the trusted Application contract and immutable intent/preparation boundary. Do not persist the UI CreationDraft or let UI supply trusted schema mappings. However, the current `CreationCommandFactory.build()` is not by itself the final placement solution: its validation and endpoint semantics must be separated into equipment-creation readiness versus optional/incomplete connection authoring.

### 10.3 A second, already-existing Core-first placement path also exists

The Application pre-commit hook `Application._coordinate_pre_commit()` already handles ordinary typed `model.create_*` commands:

1. The originating typed Core command mutates Core within the Application transaction.
2. The hook reads the transaction-visible created object from `ApplicationResult.value`.
3. It verifies the returned Core identity against the command identity.
4. If explicit presentation coordinates exist, it adds a deterministic SLD node through `AddSLDNodeCommand` / `SLDService` inside the same transaction.
5. The originating Core command remains the single history record; the SLD projection does not create a second command/history boundary.

The hook explicitly accepts `presentation_x/presentation_y`; Bus creation also supports its `x/y` fields. If no explicit coordinates exist, the hook does not invent a placement location. It preserves an already engineer-owned SLD presentation rather than replacing it.

`Application.prepare_creation_command(intent)` already prepares typed create commands from the trusted registry. The direct Core-first architecture is therefore not hypothetical: its command preparation and atomic SLD reconciliation mechanisms are present.

**Critical reconciliation:** the repository currently contains two incompatible ordinary placement lifecycles:
- generic ModelPlacementTool persists DraftEquipment and requires later Commit Network;
- typed Core-first Application creation commands can create Core equipment and SLD node in one transaction when explicit presentation coordinates are supplied.

Do not add a third path. The migration should converge the normal user-facing placement action on the existing typed Core-first Application transaction, while introducing the document-owned authoring record only for engineering configuration or connection intent that legitimately remains uncommitted. The precise boundary between immediately creatable Core equipment and incomplete authoring-only equipment must be frozen in Phase 1; it cannot be inferred from whether a required wire has been drawn.

### 10.4 Existing SLD document commands and projection

- `core/application/commands/sld_commands.py` provides `AddSLDNodeCommand` and related presentation commands.
- `core/application/services/sld_service.py` owns the SLD document mutation handlers.
- `ui/sld/sld_controller.py` exposes `add_node()` through Application execution and marks document state dirty.
- Application pre-commit reconciliation creates the SLD node from the authoritative Core result in the same Core transaction.

This is a reusable atomic Core-to-SLD projection path. It does not yet prove that a durable, not-yet-Core-bound authoring element can be represented in the same document model; that is a separate schema/API requirement.

### 10.5 Terminal and endpoint contract implications

The placement method copies the trusted contract's `terminal_contract`, `endpoint_mapping`, `required_connection_terminals`, parameter contract, conditional requirements and field dispositions into DraftEquipment. Endpoint acquisitions are converted into typed DraftEndpointReference records with explicit `draft` or `core` scope.

The Application creation registry validates that terminal requirement records cover the terminal contract exactly once and that endpoint mappings target declared terminal roles and valid typed command fields.

**Finding:** the source already contains substantial terminal semantics, but the current representation is embedded in the DraftEquipment lifecycle. Migration must transfer the semantic terminal/interface declaration to a stable, renderer-neutral document/equipment read-model contract. Symbol anchor coordinates must remain presentation metadata; terminal role and endpoint identity must remain semantic data.

**Not yet established:** this inspection does not prove that every Core equipment family creates all physical terminal objects at creation time, nor that every terminal is currently exposed to Control and Instrumentation. The cross-workspace terminal inventory remains an open Phase 0 trace.

### 10.6 Placement dependency matrix — current evidence

| Source | Current responsibility | Target responsibility | Migration disposition |
|---|---|---|---|
| `ui/creation/creation_context.py` | Transient parameters, placement, orientation, endpoint acquisition and preview validation | Transient interaction only | Retain; separate readiness predicates from graph completeness |
| `ui/creation/command_factory.py` | Build immutable CreationCommitIntent | Prepare typed creation intent | Retain/revise; do not require completed wiring to create equipment |
| `core/application/creation.py` | Trusted contract and typed command preparation | Canonical equipment creation contract | Retain and extend only if contract gaps are proven |
| `ui/tools/model_placement_tool.py` | Preview plus DraftEquipment persistence | Preview plus Application typed create/document transaction | Migrate; remove AddDraftEquipmentCommand call from normal placement |
| `ui/core/tool_manager.py` | Tool lifecycle and draft placement forwarding | Tool lifecycle and transient preview forwarding | Retain lifecycle authority; remove draft-specific placement API |
| `ui/core/controller.py` | Exposes draft placement and whole-network commit | Expose canonical placement command; no whole-network commit UI | Migrate and later retire commit wrappers |
| `core/application/draft/handlers.py` | Deferred Core equipment preparation/commit | Legacy migration adapter until retired | Retain only during compatibility window |
| `core/application/application.py::_coordinate_pre_commit` | Core mutation + atomic SLD projection | Core mutation + stable document binding/projection | Reuse; reconcile with document-owned authoring transaction |
| `core/application/commands/sld_commands.py` | Persistent SLD presentation commands | Persistent document presentation commands | Retain and extend only for document-owned authoring records |
| `core/application/services/sld_service.py` | SLD document transaction service | Unified document transaction boundary | Retain/reconcile |

### 10.7 Identity and transaction decision refined

The existing direct Core-first path uses canonical Core equipment ID plus a deterministic SLD node ID. The target no-draft architecture must not create a temporary draft ID and later replace it with a different visual node.

For equipment that can be created immediately:
- generate/allocate the canonical equipment ID at the Application command boundary;
- create Core equipment and its SLD node under one Application transaction/history record;
- preserve the same SLD node through later engineering configuration and connection edits.

For equipment that cannot yet be represented as valid Core equipment:
- persist a renderer-neutral authoring element in the SLD document with one stable authoring ID;
- do not fabricate a Core equipment object or physical terminal;
- bind a Core ID only when a valid typed creation transaction succeeds;
- preserve the same authoring element and visual identity through binding/promotion.

The criteria for the second path must be domain-defined (required parameters, minimum equipment validity, terminal/operating constraints), not based on a generic “Draft SLD” mode.

### 10.8 Phase 0 status after this trace

| Item | Status |
|---|---|
| CreationDefinition / trusted contract resolution | Source path identified |
| Preview-to-place boundary | Source path identified |
| DraftEquipment creation | Confirmed in ModelPlacementTool |
| SLD node creation on Core-first path | Confirmed in Application pre-commit |
| Separate whole-network commit | Confirmed in Application draft handler and Controller |
| CreationContext transient ownership | Confirmed |
| Core command transaction/history behavior | Static source path confirmed |
| Terminal contract capture | Confirmed in DraftEquipment creation |
| Full Core terminal materialization by equipment family | OPEN |
| Control/Instrumentation terminal projections | OPEN |
| Inspector hand-off and post-placement edit identity | OPEN |
| Save/load migration and multi-document restoration | OPEN |
| All DraftNetwork consumers | OPEN |

**Phase 0 conclusion:** ordinary placement has a clear migration seam and an existing typed Core-first transaction to reuse. The next source trace must follow the Inspector hand-off and cross-workspace terminal/interface read models before freezing placement readiness and terminal contracts.



## 11. Phase 0 source trace — Inspector and terminal/interface availability (2026-12-28)

**Inspection type:** static source fetch on the same PR #2022 working branch. No runtime, GUI, imports, tests or compilation.

### 11.1 Inspector currently has two different editing authorities

The PropertiesPanel supports both:
- creation mode, where it renders the active transient `CreationDraft`;
- selection mode, where it renders a detached `ProjectionState` for a selected object.

For a selected `identity_kind == "draft"`, the Inspector displays Draft status, placement, terminal contract and acquired endpoint references. Draft terminals and Bus attachments have their own draft-specific identity details.

`EngineeringParameterEditor.submit()` branches on identity kind:
- draft identity → `Application.prepare_draft_engineering_update()`;
- otherwise → `Application.prepare_engineering_update()`.

Both paths execute through Application, but the draft path mutates DraftNetwork while the committed path updates canonical Core equipment.

**Finding:** Inspector already has a typed, generic parameter-intent editor. The no-draft migration should preserve this UI and eliminate the identity-kind branch by making the selected authoring element's state and optional Core binding explicit in one document read model. Before Core binding, edits update the persistent SLD authoring element. After Core binding, engineering updates use the canonical Core command path and update the same SLD element's binding/presentation. Stale selection/document/revision checks must remain.

### 11.2 Creation-mode placement is distinct from post-placement Inspector editing

`PropertiesPanelWidget.set_creation_draft()` clears the selected projection target and renders the transient CreationDraft. The final placement action is exposed through the same Inspector Apply control, which is wired to the placement callback in creation mode.

After placement, selected DraftEquipment is projected with draft identity and Draft-specific terminal details. The normal Inspector Apply path then submits `EngineeringConfigurationIntent` against the draft identity.

**Finding:** the target design needs one coherent Inspector interaction model with clear states:
- transient placement preview configuration;
- persistent authoring element configuration;
- Core-bound equipment configuration.

These are not three object identities. The transient preview is a session; the two persistent states refer to the same stable document element with or without a Core binding.

### 11.3 Core equipment read model already exposes detached terminal inventory

`core/application/read_service.py` contains `NetworkReadService._terminal_inventory(model)`. It extracts, for each Core equipment terminal:
- canonical terminal ID;
- semantic terminal role;
- endpoint ID, when present;
- phase / phase ID;
- conductor / conductor ID.

`NetworkReadService._to_read_model()` attaches this inventory to `ElementReadModel.attributes["terminal_inventory"]`, alongside `terminal_connectivity` and the equipment's other detached attributes.

`ElementReadModel` freezes its attributes and is an immutable, UI-neutral snapshot.

**Finding:** Core-backed equipment already has a detached terminal inventory read model suitable for SLD/other workspace projections. It is not yet proof that every equipment family creates all required terminals at the instant of Core equipment creation. Equipment families with no terminal objects or partial terminal materialization must be identified before declaring this contract complete.

### 11.4 Instrumentation already has explicit physical source-terminal identity

The Application read model `MeasurementChannelConfigurationReadModel` carries:
- `source_id`;
- `source_equipment_type`;
- `source_terminal_reference`.

The instrumentation endpoint resolver validates that:
- a MeasurementChannel has an explicit physical source equipment identity;
- its source-terminal reference is a Core terminal endpoint;
- the endpoint's equipment identity matches the channel source ID;
- declared equipment type and endpoint equipment type do not conflict.

`SignalEndpointResolutionReadModel` carries detached physical sink-terminal and physical-route information. `InstrumentationWiringService` owns a separate, explicit `InstrumentationWiringInventory` for physical wiring records such as terminal blocks, terminal points, carriers and routes.

**Finding:** Instrumentation already distinguishes physical terminal identity, MeasurementChannel association, signal-consumer endpoint and explicit wiring inventory. The no-draft work must not replace these with generic SLD terminal visibility or synthesize a cable/core/terminal-block record merely because a terminal is shown in the Instrumentation workspace.

### 11.5 Control and Instrumentation are not simple mirrors of SLD terminals

Current evidence establishes:
- Core terminal inventory is exposed through Application read models.
- Instrumentation uses explicit MeasurementChannel source-terminal references and explicit wiring inventory.
- Signal endpoint resolution validates Control input bindings against the active ControlSignalMapping; a visible Control input without an exact mapping remains unresolved.

**Architecture consequence:** the same canonical equipment identity may be projected into several discipline workspaces, but each workspace must consume typed interfaces and maintain its own discipline-specific binding/wiring semantics. A physical Core terminal, a Control logical pin, a MeasurementChannel, a ControlSignalMapping, a Protection input, and a physical instrumentation carrier are different concepts and must not be conflated.

**Open source trace:** identify the exact Control workspace component/pin projection and whether it currently consumes physical terminal inventory, logical Control pins, or both. Also inventory how equipment-specific terminal contracts map into eligible Control I/O and Instrumentation source/sink offers.

### 11.6 Updated Phase 0 status

| Item | Status |
|---|---|
| Ordinary placement to DraftNetwork | CONFIRMED |
| Existing Core-first typed creation and atomic SLD projection | CONFIRMED |
| Inspector creation-mode transient draft | CONFIRMED |
| Inspector post-placement DraftNetwork editing branch | CONFIRMED |
| Generic typed engineering update intent | CONFIRMED |
| Core equipment detached terminal inventory | CONFIRMED |
| MeasurementChannel physical source-terminal identity | CONFIRMED |
| Instrumentation explicit wiring inventory | CONFIRMED |
| Control input binding validation | CONFIRMED |
| Terminal materialization for every equipment family | OPEN |
| Exact Control physical/logical pin projection | OPEN |
| Equipment terminal contract → Control/Instrumentation offers | OPEN |
| Full project save/load migration path | OPEN |
| Full DraftNetwork consumer inventory | OPEN |

**Next source-audit action:** trace the Control component/pin model and its Application read models; map each equipment family's canonical terminal contract to actual Core terminal inventory and discipline-eligible interfaces; then trace the normal project serializer/load/recovery path. No implementation should begin until these three maps and the remaining DraftNetwork consumer inventory are reconciled.
