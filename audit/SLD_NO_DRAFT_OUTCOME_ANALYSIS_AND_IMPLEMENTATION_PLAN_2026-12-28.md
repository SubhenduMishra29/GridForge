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
