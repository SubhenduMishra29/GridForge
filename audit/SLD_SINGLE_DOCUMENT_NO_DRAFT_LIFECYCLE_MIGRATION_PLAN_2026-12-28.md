# GridForge V2 — Eliminate the Separate Draft SLD Lifecycle

**Date:** 2026-12-28  
**Decision:** ACCEPTED PRODUCT DIRECTION — ONE PERSISTENT SLD DOCUMENT / ONE AUTHORING LIFECYCLE  
**Implementation status:** NOT YET MIGRATED; dependency and persistence design recorded.  
**Scope:** Replace the separate Application-owned DraftNetwork/DraftSLD authoring lifecycle with persistent authoring state owned by SLDDocument, while retaining Core as the authority for validated electrical equipment and topology.  
**Restrictions observed:** No production changes, tests, imports, compilation, CI, startup, runtime, GUI or numerical checks.

## 1. User requirement

Remove Draft SLD as a separate concept and lifecycle. The engineer must draw, configure, connect, save, close and reopen the SLD in any authoring state without first promoting the entire drawing into Core.

This is not a request to discard incomplete work. All valid in-progress authoring content must be preserved and moved into the persistent SLD document. Only transient cursor/gesture previews remain transient.

## 2. Existing source architecture and why deletion is unsafe

### 2.1 Existing persistent SLD document

- `ui/sld/sld_document.py` owns a persistent document ID, project identity, SLDModel, presentation layers, annotation blocks and terminal-block presentation layout.
- `ui/sld/sld_model.py` owns SLDNode and SLDConnection presentation structure. SLDNode currently has node ID, optional Core equipment ID, coordinates, symbol presentation, properties and layer. SLDConnection has node endpoints, optional semantic endpoint descriptors, route and layer.
- The existing SLD document is persisted in the project `presentations` collection.

The SLD document is therefore the correct long-lived document owner, but its current model does not yet carry the full typed authoring payload that DraftEquipment and DraftConnection carry.

### 2.2 Separate authoring aggregate

- `core/application/draft/network.py` defines DraftEquipment, DraftConnection, DraftEndpointReference and DraftNetwork. DraftEquipment carries equipment type, display name, terminal contract, engineering parameters, endpoint mappings, placement, symbol presentation, validation state, creation command metadata and layer. DraftConnection carries endpoint identities, connection kind, route and presentation metadata.
- `core/application/draft/collection.py` stores one DraftNetwork per SLD document, with project/activation scope and revision.
- `core/application/draft/handlers.py` and `core/application/commands/draft_commands.py` own authoring mutation and commit translation.
- `ui/canvas/draft_sld_projection.py`, `ui/canvas/draft_presentation_factory.py`, `ui/canvas/canvas_composition.py`, `ui/plugins/canvas_plugin.py`, `ui/events/sld_update_coordinator.py` and renderer paths project the separate aggregate into the same visible SLD canvas.

### 2.3 Current save format confirms the unwanted split

`core/persistence/project_persistence.py` currently persists:
- `presentations`: canonical SLD documents;
- `network`: validated Core Network;
- `draft_networks`: separate document-scoped authoring aggregate.

The save method validates and serializes DraftNetworkCollection independently from presentation documents. Load reconstructs it separately and attaches an active DraftNetwork to Application. This is exactly the separate persistence lifecycle to eliminate.

## 3. Target ownership model

### SLDDocument owns the complete persistent drawing and authoring state

One SLDDocument should contain:
- SLD node identities and symbol presentation;
- authoring equipment records and their typed creation/engineering payloads;
- canonical authoring terminal/interface contracts;
- SLD connections and their semantic endpoint references;
- route geometry, layers, annotations and physical drawing metadata;
- validation/commissioning state and authoring diagnostics that must survive save/reopen;
- optional stable Core equipment/connection bindings for promoted objects;
- document revision and change history through the existing Application command history.

The SLD document may contain incomplete, disconnected or not-yet-validated authoring records. These are valid persisted drawing states, not invalid Core objects.

### Core remains separate and authoritative

Core owns only:
- validated equipment and physical terminals;
- canonical electrical topology/connectivity;
- committed engineering parameters and model state;
- studies, results and validated measurement/channel dependencies.

No Qt, QGraphicsItem, symbol objects, scene geometry or SLD document objects move into Core.

### Application owns the mutation and promotion boundary

Application commands mutate the SLD document transactionally. Explicit promotion/commit translates eligible SLD authoring records into detached Core candidates, validates them, and applies Core changes atomically. Promotion updates the same SLD node's Core binding; it must not create a duplicate visual symbol or second equipment identity.

## 4. Critical distinction: persistent authoring vs transient preview

| State | Ownership | Persist? |
|---|---|---|
| Cursor-following symbol ghost before placement click | UI transient preview | No |
| Placed but incomplete/unconnected equipment | SLDDocument authoring record | Yes |
| User-configured but not yet Core-valid parameters | SLDDocument authoring record | Yes |
| In-progress wire gesture before endpoint completion | UI transient preview | No |
| Completed authoring connection between valid authoring endpoints | SLDDocument | Yes |
| Route bends, symbol transforms, labels, layers | SLDDocument | Yes |
| Validated/promotion-ready Core equipment and topology | Core, with SLD binding | Yes |
| Promotion diagnostics and unresolved authoring errors | SLDDocument/Application diagnostics | Yes where actionable/history-relevant |

The product must not use the word "draft" to describe the persisted SLD state. The target UI is simply the SLD drawing/document. Incomplete authoring objects can carry statuses such as INCOMPLETE, CONFIGURATION_REQUIRED, UNCONNECTED, INVALID or READY_FOR_COMMIT.

## 5. Identity and representation migration

Do not reuse temporary draft IDs as permanent Core equipment IDs without a formal migration rule.

Recommended identity relationships:
- stable `authoring_element_id` owned by SLDDocument;
- stable `sld_node_id` for the visual representation;
- optional `core_equipment_id` populated only after successful Core promotion;
- stable semantic terminal role/interface identity within the authoring element;
- typed authoring endpoint reference for an unpromoted element;
- canonical Core EndpointReference after promotion, with an explicit mapping from authoring element/terminal role to Core equipment/terminal role;
- stable SLD connection identity and optional Core connection binding.

The SLD node remains the same visual object across promotion. Endpoint rebinding is part of the same Application transaction as Core creation and connection mutation.

## 6. Persistence and backward migration

Introduce a versioned SLD document authoring schema inside the existing `presentations.documents[]` payload. The migration must:

1. Read legacy `draft_networks` and `draft_network` payloads.
2. Resolve each legacy DraftNetwork to its exact document ID.
3. Convert DraftEquipment into SLDDocument authoring-element records, preserving every creation parameter, terminal contract, endpoint map, validation state, placement, presentation, layer and command contract field.
4. Convert DraftConnection into persistent SLD authoring connections, preserving IDs, endpoints, route ownership/bends, layer, connection kind and project/document scope.
5. Reconcile existing SLD nodes and connection projections without duplicate symbols or duplicate wire objects.
6. Preserve explicit Core-bound equipment/connections and their ownership metadata.
7. Reject or quarantine ambiguous, dangling or conflicting records with actionable migration diagnostics; never silently drop authoring data.
8. Verify the migrated document is complete before omitting legacy draft keys from the next saved project.
9. Retain legacy readers for at least one compatibility window; new saves write the single-document form only after migration has succeeded.
10. Preserve project history integrity. Historical snapshots remain immutable; a schema migration is a transformed load view and the next save records the new representation using the existing history rules.

Do not simply remove `draft_networks` from serialization or stop restoring it. That would destroy placed-but-uncommitted equipment, authoring wires, and engineering parameters.

## 7. Command and UI migration

Replace the separate Draft command family with document-scoped SLD authoring commands, for example:
- Add/Update/RemoveSLDAuthoringElement;
- Create/UpdateRoute/Reconnect/RemoveSLDAuthoringConnection;
- SetSLDAuthoringElementParameters;
- ValidateSLDAuthoringDocument;
- PromoteSLDAuthoringElementsToCore.

The exact names must follow existing Application command conventions.

All authoring mutations must:
- target one explicit document ID and expected revision;
- preflight identity, terminal contract, endpoint and layer constraints;
- apply one atomic document transaction;
- provide inverse operations for undo/redo;
- mark the SLD document dirty;
- publish a document-scoped semantic event;
- refresh projections from the document read model.

Remove the parallel DraftSLDProjection and DraftPresentationFactory only after the SLD projection/rendering path can render both unpromoted authoring elements and Core-bound SLD nodes from one document snapshot. The canvas should not need a composite committed-plus-draft snapshot.

## 8. Promotion, connectivity and studies

Saving an SLD document is not Core promotion.

Promotion must be an explicit, per-element or selected-subgraph operation:
1. Validate authoring schema, required parameters, terminal contract, endpoint compatibility and connection incidence.
2. Build detached Core equipment and topology candidates.
3. Validate the candidate Core Network without mutating the live Network.
4. Apply the Core transaction and SLD binding/endpoint remapping atomically.
5. Record promotion provenance and preserve the authoring element ID.
6. Leave incomplete/unselected authoring elements in the SLD document unchanged.

Studies must consume only validated Core state or an explicitly requested detached study candidate. They must not silently promote the whole SLD document.

## 9. Safe implementation sequence

**Phase A — Freeze and map**
- Inventory all DraftNetwork consumers, commands, event paths, persistence/recovery, clipboard/branch replacement, Inspector, snapping, rendering and study snapshot builders.
- Classify each field as persistent document data, Core data or transient UI state.
- Define a canonical SLD authoring schema and ID mapping.

**Phase B — Document-owned authoring model**
- Add authoring elements/connections to SLDDocument and its versioned serializer.
- Add document-scoped commands, validation, revision fencing, undo/redo and read models.
- Preserve existing Core-bound SLD operations.

**Phase C — Migrate consumers**
- Placement, Inspector, snapping, WireTool, deletion, movement/transforms, insertion, branch replacement and diagnostics use SLDDocument authoring state.
- Render one SLD document snapshot.
- Control/Instrumentation/Protection projections consume canonical document/Core read models as appropriate, not a DraftNetwork mirror.

**Phase D — Persistence migration**
- Migrate legacy DraftNetwork payloads to SLDDocument authoring records.
- Reopen, save, history, recovery, multiple documents and activation preserve identities.
- New writes omit `draft_networks` only after full compatibility acceptance.

**Phase E — Remove obsolete lifecycle**
- Remove Application DraftNetwork collection/state, Draft commands/handlers, DraftSLDProjection and duplicate canvas composition.
- Remove draft save/load/restore/recovery branches and old naming/terminology.
- Retain a legacy import/migration reader until the compatibility window expires.

## 10. Acceptance criteria

- New SLD opens directly as one drawing/document; no Draft SLD concept or separate commit gate.
- Placed equipment and completed wires persist in any incomplete state.
- Save/close/reopen restores all authoring objects, geometry, parameters, terminals and connections exactly.
- No Core equipment/topology is created merely by saving.
- Explicit promotion changes Core and updates the same SLD node/bindings atomically.
- Undo/redo covers placement, configuration, connection, reconnection, insertion, deletion, movement, transforms and promotion.
- Multiple SLD documents remain isolated and project activation cannot leak authoring state.
- No lost data in legacy DraftNetwork migration.
- One canvas projection/snapshot path; no duplicate symbol or wire rendering.
- Existing Core and SLD identities remain stable; no connectivity inferred from geometry.
- Studies and downstream processing consume only valid Core state unless an explicit detached candidate workflow is requested.

## 11. Current decision and next action

The product decision is to remove Draft SLD as a separate lifecycle and make SLDDocument the single persistent authoring owner.

The immediate next action is Phase A: complete a consumer/field migration matrix and define the SLD authoring schema before changing production files. The current source code is not safe to simplify by deleting DraftNetwork because it is used by placement, snapping, wiring, Inspector, deletion, persistence, activation, commit, rendering and study snapshots.

No production implementation or runtime acceptance is claimed in this report.
