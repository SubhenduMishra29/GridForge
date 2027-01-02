# SLD Drawing Activity — How and Why Study
Date: 2026-12-28
Repository: SubhenduMishra29/GridForge
Working branch: balance/engineering-workbench-continuation-2026-12-25
Status: PARTIAL — first source-trace pass recorded; detailed operation-by-operation reconciliation remains open.
Scope: Source-only architectural study. No production implementation or runtime validation.

## 1. Purpose and governing question

This study treats drawing as an engineering authoring activity, not merely a graphics operation. For every user action it must establish:
- what the engineer intends;
- which representation owns that intent;
- which identity is created or changed;
- which Application command records the mutation;
- what is persisted and when;
- whether Core electrical state changes;
- what validation and rollback are required;
- how the result is projected, selected, inspected, saved, reopened and consumed downstream.

The target direction is one persistent SLD document and one drawing workflow. A separate Draft SLD document/lifecycle is not the desired product model. Incomplete work must be saveable without pretending it is valid Core electrical topology.

## 2. Current architectural facts confirmed in source

### 2.1 Three responsibilities are distinct
1. SLD document/model: owns drawing structure and presentation — node identity, optional Core equipment binding, coordinates, symbol presentation, properties, layers, SLD connections, route geometry and annotations. `ui/sld/sld_model.py` explicitly describes SLDNode as a UI/document representation, not the authoritative electrical equipment model.
2. Core Network: owns authoritative electrical equipment, terminal identities, connections and topology used by engineering processing.
3. Application: owns commands, trusted creation contracts, mutation coordination, validation, transactions, events, identity reconciliation and read models. UI tools should express intent and project state; they should not mutate Core directly.

### 2.2 Existing SLD document command path
`ui/sld/sld_controller.py` submits SLD presentation operations through Application commands:
- add node: AddSLDNodeCommand;
- position: SetSLDNodePositionCommand;
- symbol presentation: SetSLDNodePresentationCommand;
- properties: SetSLDNodePropertiesCommand;
- remove presentation node: RemoveSLDNodeCommand;
- layers, annotations, feeder-root metadata and route/presentation edits through corresponding commands.

Successful mutations mark the active SLD document dirty. Layer authoring checks that the target layer exists and is not locked. This is the correct general boundary for persistent drawing edits.

### 2.3 Equipment placement currently has a separate DraftNetwork route
`ui/tools/model_placement_tool.py::place_creation_draft` explicitly persists placement as Application-owned DraftNetwork state using AddDraftEquipmentCommand. It resolves a trusted creation contract from the Application registry and stores:
- draft identity and equipment type;
- active SLD layer;
- canonical terminal contract;
- engineering parameter values;
- explicitly acquired endpoint references;
- placement coordinates and presentation preview state;
- validation state and command/parameter/endpoint mappings.

The source explicitly allows position-first placement while engineering configuration remains incomplete. That is a sound user requirement, but the current storage/identity owner is DraftNetwork rather than the persistent SLD document. The preview itself is transient; the DraftNetwork authoring record is persistent. These must not be conflated.

### 2.4 Wire creation currently has more than one semantic path
`ui/tools/wire_tool.py` resolves endpoints through SnapSystem and semantic canvas hits. It distinguishes committed equipment terminals, DraftNetwork equipment terminals, draft Bus attachments and committed Bus attachments. Ambiguous terminal hits fail closed. Grid-only cursor positions are not accepted as electrical endpoints. It preflights candidate connections against the active document and DraftNetwork snapshot before issuing a command.

The tool imports both CreateSimpleWireConnectionCommand and CreateDraftConnectionCommand. This indicates a split between committed Core connectivity and DraftNetwork authoring. The tool also calculates a presentation route and passes it separately from canonical endpoint identities. Route geometry is presentation data; it must not become the electrical connectivity authority.

### 2.5 Selection and deletion are currently mixed-representation operations
`ui/sld/sld_controller.py::delete_selection` reads:
- Core Network elements and Simple Wires;
- the active document's SLD nodes and connections;
- DraftNetwork equipment and connections.

It resolves identities across these stores, checks locked layers and dependencies, composes a batch of Application commands, and distinguishes Core equipment deletion, Core wire deletion, DraftNetwork removal and SLD-only presentation removal. This is evidence that DraftNetwork is woven into normal drawing selection/deletion rather than being only an isolated preview feature.

The simple `remove_node` path intentionally removes only the SLD representation; it does not infer Core equipment deletion. Engineering deletion requires an explicit compound Application command. This separation is correct in principle, but the user-facing semantics must be unambiguous: removing a symbol, deleting equipment, and removing an electrical connection are different operations.

## 3. Drawing activity — how and why

| Activity | Current source-level mechanism | Why it exists / engineering invariant | Study disposition |
|---|---|---|---|
| Select tool / canvas target | Canvas hit semantics and selection state; controller resolves document identities | Prevent visual proximity from being mistaken for engineering identity | Trace hit-test, selection, multi-select and cross-document staleness |
| Place equipment | ModelPlacementTool + CreationContext; persists AddDraftEquipmentCommand to DraftNetwork | Allow engineer to place a symbol before every parameter/terminal is configured | Migrate persistent authoring record into SLD-owned element intent without losing trusted Application creation contract |
| Preview while placing | CreationDraft and SymbolPreviewItem / preview layer | Give immediate visual feedback without committing each mouse movement | Keep preview transient; persist only meaningful authoring commands |
| Bind equipment | SLDNode.equipment_id and explicit Core identities / projection ownership | A symbol may represent Core equipment, but symbol identity is not equipment identity | Define explicit stable binding and unresolved/unbound state |
| Move / arrange | SetSLDNodePositionCommand; arrange_nodes currently issues position commands per placement | Layout changes must be undoable and dirty the presentation document | Reconcile group move atomicity and avoid many independent undo entries for one arrange action |
| Rotate / mirror / scale | SetSLDNodePresentationCommand and group transform commands | Symbol orientation is presentation; it must not alter electrical terminal identity or topology | Verify terminal-anchor transform follows symbol geometry consistently |
| Draw wire | SnapSystem resolves explicit endpoint identity; WireTool preflight; draft or Core command | Electrical connectivity must be explicit terminal/Bus attachment incidence, never inferred from a drawn line or nearby symbol | Unify authoring path around persistent SLD intent and explicit endpoint descriptors |
| Route wire | ConnectionRouter / route points / SLDRoute persisted on SLD connection | Route is for legibility and CAD presentation, not electrical continuity | Preserve bends and ownership through move, reconnect, insertion, undo/redo and save/reopen |
| Reconnect endpoint | WireTool endpoint resolution and command paths | Reconnection changes electrical incidence; stale or ambiguous endpoints must fail closed | Trace both-end reconnection, dependency validation and rollback |
| Insert equipment into branch | ElectricalInsertionTool / Application ElectricalInsertionService / SLDService reconciliation | Replace one connection with valid equipment terminals and two connections without losing original route | Verify route split, IDs, lineage, terminal incidence and transaction undo |
| Delete symbol/equipment/wire | SLDController mixed selection batch and dedicated Core/Draft/SLD commands | Avoid orphan symbols, phantom Core objects, dangling connections and accidental cascade | Define one explicit user intent per delete mode and dependency-closed transaction |
| Undo / redo | Application command history and transaction inverses | Restore exact pre-operation engineering and presentation state | Verify compound edits restore both SLD and Core identities, route, selection and dirty state |
| Save / reopen | ProjectPersistenceService stores presentations and Core network separately; DraftNetwork also separately stored | Preserve both the engineer's drawing and validated electrical network across sessions | Replace draft persistence with SLD-owned authoring state and coordinated project revision recovery |
| Validate / promote | Trusted Application creation contract and commit handlers; candidate Core Network validation | Only well-formed engineering intent may become authoritative Core equipment/connectivity | Build detached candidate from persistent SLD intent; validate before atomic Core promotion |

## 4. Why the current DraftNetwork footprint matters

DraftNetwork is not merely a visual preview. It currently participates in equipment placement, wire authoring, endpoint snapping, preflight, selection/deletion, Inspector projections, canvas projections/rendering, bootstrap restoration, commit commands and detached study-candidate construction. Therefore deleting DraftNetwork classes or simply changing a tool import would break multiple workflows.

The migration must inventory and replace every dependency, including:
- Add/Update/RemoveDraftEquipment and Add/Create/Remove/Update/ReconnectDraftConnection commands;
- DraftNetworkCollection and per-document ownership;
- draft endpoint references and endpoint identity adapters;
- draft canvas projection and rendering composition;
- selection and Inspector read models;
- SLDController deletion and mixed-selection resolution;
- bootstrap restore/activation and document lifecycle;
- CommitNetworkHandler and stale-snapshot protections;
- DraftStudyNetworkBuilder and study provenance.

The target is not to move DraftNetwork wholesale into Core. It is to place persistent, possibly incomplete engineering authoring intent in the SLD document/Application boundary, then create a detached Core candidate for validation and promotion.

## 5. Target lifecycle principles

1. One SLD document is the persistent drawing workspace. No parallel Draft SLD document or separate draft canvas.
2. Every committed user drawing action that changes meaningful authoring state is persisted as an SLD document revision. Mouse-move previews remain transient.
3. An SLD element can be unbound, bound, or needs-attention. Incomplete authoring state is retained and visibly diagnosed; it is not silently discarded and is not represented as valid Core equipment.
4. SLD node/connection IDs, Core equipment/connection IDs, terminal IDs and endpoint references are distinct typed identities with explicit mappings.
5. A drawn line has no electrical meaning until explicit endpoint references and engineering rules establish connectivity.
6. Symbol position, orientation, route geometry, layers and annotations are presentation state. They must not independently mutate Core topology.
7. Application commands coordinate cross-representation changes. Multi-object operations (branch insertion, reconnection, compound deletion, promotion) must be transactional and undoable as one engineering intent.
8. Core candidate construction is detached. Validate equipment contracts, endpoint resolution, terminal incidence, duplicate IDs, connectivity rules and final topology before promotion.
9. Project save/recovery must preserve the SLD authoring document and Core Network consistently. Failure between persistence stages must not silently create mismatched revisions.
10. Presentation-only edits should not invalidate engineering studies when the electrical network revision is unchanged. Track presentation revision separately from electrical/source revision.

## 6. Confirmed risks / gaps to investigate next

- Placement writes persistent DraftNetwork state, while SLDController already provides persistent SLD node commands. The two paths have not yet been reconciled.
- WireTool understands both draft and committed endpoint domains and imports two connection command families. A single explicit authoring model is not yet established.
- Selection/deletion must inspect three stores (SLD, Core, DraftNetwork), increasing identity ambiguity and destructive-operation complexity.
- SLDController.remove_node is presentation-only, while delete_selection may remove Core equipment or draft equipment. The UI contract must clearly distinguish these intents.
- arrange_nodes currently loops through individual set_node_position commands; verify whether this creates multiple history entries instead of one atomic arrange operation.
- The complete command-handler/transaction inverse behavior for move, rotate, reconnect, insertion, delete, undo/redo and save/reopen has not yet been traced end-to-end.
- Exact autosave/checkpoint semantics and recovery behavior have not yet been confirmed.
- Study consumers and cross-workspace mappings still need to be traced after the authoring contract is settled.

## 7. Next detailed source-trace sequence

A. Placement: catalogue/tool activation → CreationContext → transient preview → persistent authoring command → Inspector configuration → validation → Core candidate creation → SLD/Core binding.
B. Terminal identity: equipment definitions → terminal contracts → symbol terminal anchors → scene hit testing → SnapSystem → endpoint reference serialization.
C. Wire lifecycle: start endpoint → target endpoint → preflight → route generation → command dispatch → SLD projection → route editing → reconnect either end → save/reopen.
D. Geometry editing: move, group move, rotate, mirror, scale, arrange, zoom-independent terminal snapping and route endpoint preservation.
E. Branch editing: CT/PT/CVT and other insertion arrangements; branch split/replacement; lineage and route preservation.
F. Deletion and history: symbol-only removal vs equipment deletion vs connection deletion; dependency closure; locked layers; atomic undo/redo.
G. Persistence/recovery: document revisions, dirty tracking, save checkpoints, crash recovery, migration of existing DraftNetwork projects.
H. Promotion and consumers: detached candidate validation, Core topology creation, study source revisions, Control/FBD/Protection/report identity mapping.

For each operation, record exact source path, entry point, command, handler, state mutation, inverse, event, projection, persisted DTO, validation, failure path and acceptance status.

## 8. Status and verification boundary

- Source paths inspected in this pass: `ui/sld/sld_controller.py`, `ui/sld/sld_model.py`, `ui/tools/model_placement_tool.py`, `ui/tools/wire_tool.py`, `core/application/commands/sld_commands.py`, plus the existing DraftNetwork and persistence architecture findings recorded in the 2026-12-28 architecture outcome.
- This is an initial architecture and lifecycle trace, not an exhaustive drawing audit.
- No production code was changed.
- No tests, imports, compilation, lint, CI/workflows, startup, runtime, GUI or numerical checks were run.
- Drawing activity study remains PARTIAL. Do not mark SLD drawing acceptance complete.
