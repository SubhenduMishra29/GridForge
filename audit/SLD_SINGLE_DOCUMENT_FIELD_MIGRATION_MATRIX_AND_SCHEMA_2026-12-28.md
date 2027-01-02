# SLD Single-Document Migration — Field Matrix and Canonical Authoring Schema

**Date:** 2026-12-28  
**Status:** SOURCE STUDY COMPLETE FOR THE CURRENT DRAFT AGGREGATE; DOCUMENT SCHEMA PROPOSED, NOT IMPLEMENTED  
**Parent decision:** `audit/SLD_SINGLE_DOCUMENT_NO_DRAFT_LIFECYCLE_MIGRATION_PLAN_2026-12-28.md`  
**Scope:** Map every persisted DraftNetwork field to a durable owner inside SLDDocument, define identity/binding rules and specify migration invariants.

## 1. Source baseline

Current inspected source:
- `core/application/draft/network.py`: DraftEndpointReference, DraftEquipment, DraftConnection, DraftNetwork.
- `core/application/draft/collection.py`: one DraftNetwork per document, project and activation scope, revisions and snapshots.
- `ui/sld/sld_document.py`: SLDDocument currently serializes document identity, metadata, SLDModel, annotation blocks and layers.
- `ui/sld/sld_model.py`: SLDNode and SLDConnection persist visual nodes/connections, geometry, presentation, semantic endpoint descriptors and layer.
- `core/persistence/project_persistence.py`: serializes `presentations` and `draft_networks` independently.
- `ui/canvas/draft_sld_projection.py`: creates a second canvas snapshot from DraftNetwork and listens to DraftChanged, ProjectLoaded and ProjectClosed.
- `ui/canvas/canvas_composition.py`: composes committed SLD snapshot and DraftSLDCanvasSnapshot before rendering.

The current SLDDocument constructor has no authoring collection. Its `to_dict()` and `from_dict()` likewise have no document-owned authoring payload. This is the structural change required before the separate lifecycle can be removed.

## 2. Field-by-field migration matrix

### 2.1 DraftEquipment

| Existing field | Meaning / current contract | Target SLDDocument field | Migration rule |
|---|---|---|---|
| `draft_id` | Current authoring equipment identity | `authoring_element_id` | Preserve exact value as stable authoring ID; never silently regenerate. Keep a legacy alias during migration if downstream code requires it. |
| `equipment_type` | Registry equipment type | `equipment_type` | Preserve canonical registry key and validate against the current equipment/creation registry. |
| `display_name` | Engineer-visible name | `display_name` | Preserve exactly; presentation label is not identity. |
| `terminal_contract` | Ordered semantic terminal roles | `terminal_contract.roles` | Preserve order and exact role strings; validate against versioned equipment creation contract. |
| `engineering_data` | Values entered/configured before Core promotion | `engineering_parameters.values` | Deep-copy losslessly; retain units, provenance, null/omitted distinction and unknown legacy keys. |
| `endpoints` | Role-keyed self-terminal references | `terminal_contract.endpoint_bindings` (compatibility metadata only) | Preserve but do not treat as topology authority. Actual incidence remains in authoring connections. |
| `placement` | Optional scene coordinate | `placement.position` | Preserve finite coordinates. Normally reconcile with SLDNode position; conflict must be diagnosed, not arbitrarily resolved. |
| `presentation` | Symbol-specific properties/rotation/style | `symbol_presentation` | Merge with existing SLDNode presentation only through explicit precedence rules; preserve fields not understood by current renderer. |
| `validation_state` | Authoring validation status/details | `validation` | Preserve diagnostics/status as authoring state, but recompute derived diagnostics against current contracts after load. Distinguish stored acknowledgement/provenance from recomputable validity. |
| `command_type` | Core creation command identity | `creation_contract.command_type` | Preserve for promotion adapter; validate against registered creation handler. |
| `id_field` | Core command's identity field | `creation_contract.id_field` | Preserve and schema-validate; do not infer from equipment type at migration. |
| `parameter_mapping` | Authoring field → creation command field mapping | `creation_contract.parameter_mapping` | Preserve exactly and version contract semantics. |
| `endpoint_mapping` | Terminal role → Core command endpoint field mapping | `creation_contract.endpoint_mapping` | Preserve; must not imply terminal is connected. |
| `required_connection_terminals` | Roles subject to explicit connection requirements | `creation_contract.required_connection_terminals` | Preserve; validate only at promotion/commit stage, not at save. |
| `parameter_contract` | Typed parameter definitions | `creation_contract.parameter_contract` | Preserve full metadata, units, constraints, defaults and editor hints. |
| `conditional_requirements` | Conditional creation requirements | `creation_contract.conditional_requirements` | Preserve full condition/requirement data; re-evaluate on configuration changes. |
| `command_field_dispositions` | Workflow disposition for command fields | `creation_contract.field_dispositions` | Preserve kind/reason/workflow; do not silently default unsupported values. |
| `layer_id` | SLD presentation layer | SLDNode.layer_id (canonical visual owner) plus authoring record reference | Preserve exact layer; require matching layer in same document. Avoid duplicate independently mutable layer IDs. |

### 2.2 DraftConnection

| Existing field | Meaning / current contract | Target SLDDocument field | Migration rule |
|---|---|---|---|
| `connection_id` | Stable authoring wire identity | `authoring_connection_id` | Preserve exact ID. If a visual SLDConnection already represents it, bind the two; do not create a duplicate wire. |
| `source` | Typed authoring endpoint | `source_endpoint` | Preserve endpoint kind, scope, object ID, terminal role, equipment type or Bus attachment identity. Resolve legacy aliases only with exact unambiguous mapping. |
| `target` | Typed authoring endpoint | `target_endpoint` | Same as source. Distinctness and endpoint compatibility remain validated invariants. |
| `connection_kind` | Currently constrained to `simple_wire` | `connection_kind` | Preserve. Do not reinterpret Line/Cable assets as wire connections; they remain equipment elements. |
| `route` | Presentation route and ownership/bend data | SLDConnection.route | Preserve complete route metadata, including route mode, ownership, bend points and any extension fields. Geometry is never electrical incidence. |
| `validation_state` | Authoring wire validation | `validation` | Preserve source evidence/status; recompute derived endpoint/compatibility diagnostics after load. |
| `layer_id` | Presentation layer | SLDConnection.layer_id | Preserve exact layer and validate against document layer registry. |

### 2.3 DraftEndpointReference

| Existing field | Meaning | Target endpoint union | Rule |
|---|---|---|---|
| `kind` | terminal or Bus attachment | `kind` | Keep discriminated union; reject unknown values. |
| `object_id` | authoring equipment or Bus identity | `authoring_element_id` or `bus_id` | Map only through explicit identity tables; no fuzzy name matching. |
| `terminal_role` | semantic equipment terminal | `terminal_role` | Preserve role; it is canonical semantic endpoint identity, not a scene anchor. |
| `attachment_id` | Bus attachment identity | `attachment_id` | Preserve independently from Bus symbol/node identity. |
| `equipment_type` | terminal owner type | `equipment_type` | Preserve and verify against the referenced authoring element. |
| `scope` | currently authoring/draft scope | `scope` | Migrate to explicit `authoring` scope; retain a legacy parser for `draft`. A Core endpoint is a separate typed variant, not a guessed string substitution. |

### 2.4 DraftNetwork and DraftNetworkCollection envelope

| Existing field | Target | Migration rule |
|---|---|---|
| `project_id` | SLDDocument.project_id | Must exactly match containing document/project. |
| `activation_generation` | Application activation fence, not durable drawing content | Do not persist as document engineering state. Retain as a load-session fence in Application; never use it to rewrite authoring IDs. |
| `revision` | SLDDocument authoring/document revision | Fold into monotonic document revision/change sequence. Preserve legacy revision as migration provenance if needed; do not reset to zero. |
| `snapshot_id` | Document snapshot/change identity | Map to document revision snapshot metadata or history record; maintain monotonic stale-command rejection. |
| `equipment[]` | `authoring.elements[]` | Migrate each item exactly once, deterministic order by stable ID for serialization. |
| `connections[]` | `authoring.connections[]` | Migrate each item exactly once; preserve IDs and route. |
| `validation_state` | `authoring.validation` | Preserve document-level diagnostics and provenance; recompute derived results. |
| Collection `documents[]` | exact owning SLDDocument | Every entry must resolve to exactly one document ID. No copying across documents. |
| Legacy single `draft_network` | active document only | Use the saved active document ID as current loader does; if ambiguous or missing, fail migration with actionable diagnostics. |

## 3. Canonical document-owned schema proposal

Add a versioned `authoring` member to each SLD document payload. This is part of the SLD document, not a second project-level object or a Core model.

```json
{
  "schema": 2,
  "document_id": "sld-document-id",
  "project_id": "project-id",
  "document_type": "sld",
  "name": "Main SLD",
  "metadata": {},
  "model": {
    "nodes": [],
    "connections": []
  },
  "annotation_blocks": [],
  "layers": [],
  "authoring": {
    "schema": 1,
    "revision": 1,
    "elements": [
      {
        "authoring_element_id": "stable-authoring-id",
        "sld_node_id": "visual-node-id",
        "core_binding": null,
        "equipment_type": "registry-key",
        "display_name": "Equipment label",
        "terminal_contract": {
          "schema": 1,
          "roles": ["terminal-role-a", "terminal-role-b"],
          "interfaces": []
        },
        "engineering_parameters": {
          "values": {},
          "provenance": {}
        },
        "creation_contract": {
          "command_type": "registered-command",
          "id_field": "equipment_id",
          "parameter_mapping": {},
          "endpoint_mapping": {},
          "required_connection_terminals": [],
          "parameter_contract": [],
          "conditional_requirements": [],
          "field_dispositions": {}
        },
        "validation": {
          "status": "incomplete",
          "diagnostics": [],
          "last_validated_contract_version": null
        },
        "lifecycle": {
          "status": "authoring",
          "promoted_revision": null
        }
      }
    ],
    "connections": [
      {
        "authoring_connection_id": "stable-authoring-connection-id",
        "sld_connection_id": "visual-connection-id",
        "source_endpoint": {
          "kind": "terminal",
          "scope": "authoring",
          "authoring_element_id": "stable-authoring-id",
          "equipment_type": "registry-key",
          "terminal_role": "terminal-role-a"
        },
        "target_endpoint": {},
        "connection_kind": "simple_wire",
        "validation": {
          "status": "unvalidated",
          "diagnostics": []
        }
      }
    ],
    "legacy_migration": {
      "source_schema": 1,
      "completed": true,
      "source_snapshot_id": "legacy-snapshot-id"
    }
  }
}
```

This is a schema illustration, not a production serializer contract. The exact field names and schema version must be finalized against canonical SLD schema validators and current endpoint DTOs before implementation.

### 3.1 Deliberate separation of authored semantics and visual geometry

The `authoring` subdocument stores semantic engineering authoring records. Existing `model.nodes[]` and `model.connections[]` remain the visual SLD representation:
- each authoring element binds to exactly one SLDNode;
- each authoring connection binds to at most one SLDConnection;
- a visual-only annotation/shape can exist without an authoring element;
- a promoted Core-bound symbol remains the same SLDNode;
- rendering obtains one document snapshot and resolves both visual and authoring semantics without layering a separate Draft canvas.

This preserves the existing SLDModel role and avoids placing Qt/rendering objects in Core.

### 3.2 Identity invariants

1. `authoring_element_id` is stable for the life of the authored object.
2. `sld_node_id` is stable for the life of the visual node.
3. A binding table explicitly maps authoring element to SLD node; names and coordinates never establish identity.
4. `core_binding` is absent until successful Core promotion; afterward it contains the canonical Core equipment ID and model type.
5. Terminal identity is equipment/authoring identity plus semantic terminal role. UI marker IDs and labels are not canonical.
6. A connection's endpoint references, not route geometry, define incidence.
7. A Core-bound endpoint must carry a typed Core identity; no ambiguous dual meaning of `object_id`.
8. A visual SLDConnection and semantic authoring connection share explicit IDs/bindings; duplicate wires are prohibited.
9. Bus attachment IDs remain distinct from Bus equipment identity.
10. All references are document/project scoped and checked during deserialization.

## 4. Revision and transaction model

The document requires two independently meaningful revision dimensions:
- **presentation_revision**: symbol positions, routes, labels, layers, annotations and other visual edits;
- **engineering_authoring_revision**: equipment parameters, terminal contracts, authoring endpoints/connections, validation acknowledgements and promotion bindings.

A command may advance one or both. Application's aggregate document revision remains monotonic for optimistic concurrency and undo/redo. Presentation-only route edits must not invalidate electrical studies. Engineering-authoring edits invalidate relevant authoring validation and any detached promotion candidate derived from an older revision. Core study revisions continue to follow Core network/study dependencies, not every SLD visual edit.

Every command is document-scoped and includes expected document/authoring revision. Mutation, inverse operation, dirty state and event publication are atomic. Failed preflight must leave both document and Core unchanged.

## 5. Load and migration algorithm

1. Parse and validate the project and presentation collection using existing schema gates.
2. Load each SLDDocument without modifying its serialized state.
3. Read legacy `draft_networks` collection, or legacy single `draft_network`.
4. Resolve every legacy collection entry to exactly one SLDDocument by document ID.
5. Build an identity map for authoring equipment, visual nodes, authoring connections, visual connections and Core-bound entities.
6. Convert DraftEquipment fields using the matrix above.
7. Convert DraftConnection and endpoint references, resolving only exact typed IDs.
8. Reconcile duplicate visual records:
   - if an SLDNode/SLDConnection explicitly identifies the same legacy object, bind it;
   - if there are multiple candidates or conflicting geometry/endpoint data, stop with migration diagnostics;
   - never create a second symbol/wire just to make the migration pass.
9. Validate layer references, terminal-role contracts, endpoint scope, uniqueness, document ownership and referential integrity.
10. Preserve original legacy payload in a migration archive/provenance field until the new authoring payload is serialized and verified.
11. Mark the loaded document as migration-pending; do not silently mark it clean before the new representation is durably saved.
12. On save, serialize the complete new SLD document and only then omit project-level draft keys. If any document migration is incomplete, retain the legacy payload and refuse destructive downgrade.
13. Reopen the newly saved project and compare identities, field payloads, connections, route geometry and authoring state at the data-model level before declaring migration accepted.

## 6. Required consumer changes

| Consumer | Current source of truth | Target source | Required transition |
|---|---|---|---|
| Tool Shelf / ModelPlacementTool | CreationDraft then DraftEquipment | transient preview then SLDDocument authoring element | Place creates persistent authoring element in active SLD document; preview remains transient. |
| Inspector / SelectionProjectionCoordinator | DraftNetwork lookup by draft ID | document authoring read model | Selection resolves authoring ID and typed parameter contract from active SLDDocument. |
| Parameter editor / Apply Draft Changes | UpdateDraftEquipmentCommand | UpdateSLDAuthoringElementCommand | Same identity, transaction inverse, validation invalidation and scoped event. |
| WireTool / SnapSystem | DraftEndpointReference + Core endpoint adapter | unified typed AuthoringEndpointReference/CoreEndpointReference union | Resolve terminals from document authoring contracts and Core read model; preserve fail-closed ambiguity. |
| Draft connectivity resolver | DraftNetwork graph | SLDDocument authoring connection graph | Validate endpoint incidence from semantic refs only. |
| Deletion / selection batch | mixed Core, SLD and DraftNetwork reconciliation | one document authoring transaction plus Core transaction | Explicit dependency policy; no orphaned references or implicit Core deletion. |
| Move/transform | SLD nodes and DraftNetwork placement may be separately read | SLDNode position as visual authority; authoring record references node | One position; no duplicate placement coordinate after migration. |
| Route editing | DraftConnection and SLDConnection route paths | bound authoring/visual connection record | One route owner and one command path. |
| Insertion into existing wire | Core insertion plus SLD companion reconciliation | same transaction updates Core plus document authoring/presentation bindings | Preserve insertion mapping, route and stable authoring identity. |
| Canvas projection/render | committed SLD snapshot + DraftSLDCanvasSnapshot | one SLDDocument projection snapshot | Remove composite canvas and DraftSLDProjection after parity. |
| Project persistence/recovery | presentations + draft_networks | SLDDocument authoring payload | Legacy import only; new saves have one SLD authoring owner. |
| Undo/redo | Draft command handlers and document/Core commands | unified document commands and coordinated Core promotion transaction | Preserve inverses and command ordering across all object states. |
| Study snapshots | detached DraftNetwork plus Core snapshots | explicit detached SLD authoring candidate and validated Core snapshot | No silent whole-document promotion; candidate revisions are fenced. |
| Cross-workspace Control/Instrumentation | Core inventory/events plus explicit wiring inventories | typed interface read model sourced from authoring/Core state | Publish only eligible interface terminals; physical wiring remains explicit. |

## 7. Critical design clarifications

### 7.1 Do not put every SLD object into Core

An incomplete equipment object is a valid SLD authoring record but not a Core equipment object. A drawing line is not a conductor unless its endpoint identities and explicit engineering command establish a connection. Geometry does not infer topology.

### 7.2 Do not store placement twice

The current DraftEquipment stores placement while SLDNode stores position. The new model must select SLDNode as the single visual position authority. During migration:
- if only one position exists, use it;
- if both exist and match within the canonical serialization precision, bind;
- if they differ, preserve both in migration diagnostics/provenance and require deterministic reconciliation or engineer resolution;
- never silently overwrite one with the other.

### 7.3 Do not confuse terminal contract with actual connections

The terminal contract declares which semantic roles exist. It does not assert that they are connected. Only authoring connection records establish authoring graph incidence. Core terminal roles remain the authority after promotion.

### 7.4 Preserve explicit field dispositions

The command field dispositions distinguish metadata, operating point, later configuration, lifecycle/operational state, measurement association, provisional defaults and not-applicable fields. These classifications must survive migration; otherwise promotion can silently omit or incorrectly apply engineering fields.

### 7.5 Do not migrate activation generation as permanent document identity

Activation generation is a stale-command/project-lifecycle fence. It belongs in Application session state, not in the engineering identity of the SLD document. Document ID, project ID, authoring IDs and monotonic document revisions remain durable.

## 8. Exit criteria for schema design

Before production changes:
- schema version and canonical validators are defined;
- all fields in Sections 2.1–2.4 have an explicit target and migration rule;
- endpoint union covers authoring equipment terminals, Bus attachments and Core endpoints;
- existing SLD nodes/connections can bind without duplication;
- one visual position and one route owner are defined;
- unknown legacy fields are preserved or migration fails visibly;
- document-level revision and undo/redo semantics are agreed;
- project history, save/reopen and recovery behavior are specified;
- consumer inventory is complete, including clipboard, branch replacement, insertion, deletion, activation and detached study builders.

## 9. Conclusion

The migration is feasible without losing incomplete drawing work, but it is a document-model migration, not a class deletion. SLDDocument must become the persistent aggregate containing both visual SLD structure and typed engineering authoring records. The Core Network remains separate and receives only explicitly promoted, validated engineering state.

**Next:** map command ownership and transaction boundaries for ordinary Tool Shelf placement, Inspector configuration and wire creation against this proposed document schema; then implement the document-owned aggregate in a controlled migration. No production code changes or runtime checks are claimed.
