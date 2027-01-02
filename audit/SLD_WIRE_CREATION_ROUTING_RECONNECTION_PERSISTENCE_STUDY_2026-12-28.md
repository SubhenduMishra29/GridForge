# SLD Drawing Study — Wire Creation, Routing, Reconnection, History and Persistence
Date: 2026-12-28
Parent: audit/SLD_DRAWING_ACTIVITY_HOW_WHY_STUDY_2026-12-28.md
Related: audit/SLD_TERMINAL_IDENTITY_SNAPPING_ENDPOINT_STUDY_2026-12-28.md; audit/SLD_POST_PLACEMENT_INSPECTOR_CONFIGURATION_STUDY_2026-12-28.md
Status: PARTIAL — static source trace complete for WireTool, routing, DraftConnection commands, Core Simple Wire commands, SLD route ownership and persistence serialization; route edit/reconnect UI invocation and full undo/reopen acceptance remain open.
Branch: balance/engineering-workbench-continuation-2026-12-25

## 1. Main finding

The current implementation has three related but distinct wire lifecycles:
1. A wire between at least one uncommitted endpoint is stored as a persistent DraftConnection in the document-scoped DraftNetwork. It carries explicit source/target endpoint descriptors plus route and layer.
2. A wire between committed Core endpoints is created as a Core SimpleWireConnection through Application. Application pre-commit creates a separate persistent SLD presentation companion with independent SLD connection ID and semantic endpoint descriptors.
3. Route editing of a persistent SLD connection is a presentation-only SLD command. Draft route editing is a DraftNetwork command. Core endpoint reconnection is a Core connectivity command.

This architecture correctly separates electrical incidence from route geometry, but it also confirms why the DraftNetwork removal must be a migration of durable connection intent and editing commands, not a class deletion.

## 2. Wire gesture and transient preview

Source: ui/tools/wire_tool.py; ui/connections/connection_preview.py; ui/core/snap_system.py.

1. WireTool captures first endpoint only from a canonical object snap; grid snaps are explicitly excluded.
2. EndpointIdentityAdapter verifies the presentation source and semantic role, then returns canonical EndpointReference. If the snapped symbol is draft-owned, WireTool assigns DraftEndpointReference scope only after identity checks.
3. The first click captures active SLD document ID and active layer ID. This prevents a two-click gesture from combining endpoints from different SLD documents.
4. The first endpoint is held in ConnectionPreview; pointer movement updates only preview state and route points. No persistent connection is created by pointer movement or release.
5. The second click resolves the exact target endpoint, rejects same-equipment terminal pairs, runs Application preflight, computes a collision-free route, and submits one command.
6. Success clears preview state; failure retains the source endpoint and targeted rejection feedback so the user can correct the target without restarting.

Why: the gesture is transient; the resulting connection is a deliberate user command. A pointer hover must never create or mutate electrical topology.

## 3. Mixed committed/draft endpoint handling

WireTool._as_draft_endpoint converts a Core EndpointReference to a DraftEndpointReference with scope='core' when one endpoint is uncommitted. A draft endpoint retains draft scope. This allows one draft connection to explicitly reference:
- draft equipment ↔ draft equipment;
- draft equipment ↔ committed Core equipment;
- draft equipment ↔ committed Core Bus attachment;
- draft Bus attachment ↔ committed/draft endpoint.

Application preflight binds to the active SLD document and captures DraftNetwork snapshot ID and revision. It validates the current candidate and rejects a changed document/snapshot/revision. The handler revalidates against the active Core Network before adding the connection.

The important invariant is that a mixed draft connection is still authoring intent, not a Core SimpleWireConnection. Its endpoint descriptors identify which side is draft and which side is already Core-owned. Core connectivity is not partially mutated.

## 4. Orthogonal route generation and constraints

Sources: ui/tools/wire_tool.py; ui/connections/connection_router.py.

- ConnectionRouter is renderer-neutral and scene-coordinate based; it has no electrical authority.
- It computes rectilinear paths around obstacle bounds using a visibility-grid/orthogonal route search.
- It rejects blocked paths, zero-length segments, non-orthogonal segments and conflicts with existing routes.
- It rejects crossings because geometry alone cannot prove a canonical shared electrical endpoint. A geometric intersection does not create a junction.
- It uses endpoint identity only to reason about permitted touches at actual shared endpoints.
- WireTool scales obstacle clearance and route clearance inversely with current view scale.
- The persisted route payload stores routing mode, ownership and interior bend points only. Source and target coordinates are resolved from endpoint anchors at render time.
- Preview geometry is transient and owned by the preview layer. It is not an SLD document connection.

Why: route bends are a projection of endpoint incidence plus layout constraints. They are not the electrical graph.

## 5. Draft connection creation and mutation

Source: core/application/commands/draft_commands.py; core/application/draft/handlers.py; core/application/draft/network.py.

Draft WireTool creation submits CreateDraftConnectionCommand with:
- stable draft connection ID;
- explicit source and target DraftEndpointReference descriptors;
- connection_kind='simple_wire';
- route metadata;
- active SLD layer.

DraftCommandHandlers.add_connection:
1. resolves the active document's DraftNetwork;
2. reconstructs immutable DraftConnection;
3. validates endpoint ownership, terminal contract, duplicate/compatibility and network references before recording undo;
4. snapshots exact authoring state for transaction inverse;
5. adds the connection and returns its identity.

Route edit:
- UpdateDraftConnectionRouteCommand captures project ID, activation generation, connection ID and replacement route.
- Handler validates project and activation scope, resolves exact existing connection, constructs replacement preserving source, target, kind and layer, revalidates, records undo and changes route only.
- It does not alter electrical endpoint incidence.

Reconnect:
- ReconnectDraftConnectionCommand captures connection ID, expected source/target, which end changes, replacement endpoint, project ID, activation generation and document ID.
- Handler rejects stale expected endpoints or activation, validates replacement and candidate graph, and atomically replaces exactly one endpoint.
- It preserves connection ID, route, layer and connection kind; resets validation state.
- Transaction inverse restores the previous immutable connection snapshot guarded against unrelated concurrent replacement.

Remove:
- Remove command snapshots authoring state and removes by connection ID; inverse restores the snapshot.

## 6. Committed Core Simple Wire lifecycle

Sources: core/application/commands/simple_wire_commands.py; core/application/services/simple_wire_service.py; core/application/application.py; core/application/services/sld_service.py.

Create:
1. CreateSimpleWireConnectionCommand normalizes EndpointReference values into TopologyEndpointReference values and carries connection ID plus optional presentation route/layer.
2. SimpleWireConnectionService validates endpoint kinds, active Network membership, terminal references and terminal compatibility; creates Core SimpleWireConnection.
3. Network.add_simple_wire_connection enforces connectivity constraints. Transaction inverse removes that exact Core relationship.
4. Application pre-commit resolves each canonical endpoint to exactly one SLD node and constructs semantic SLDEndpoint descriptors.
5. It creates a persistent SLD companion with deterministic ID sld-wire-{core_connection_id}, route payload from command, layer, connection_kind=SIMPLE_WIRE, presentation_owner=projection, projection_source=core_transaction and core_connection_id.
6. Both Core connectivity and SLD presentation mutation occur inside the originating Application transaction. SLD does not create a second command-history boundary.

Remove:
- RemoveSimpleWireConnectionCommand carries connection ID and endpoint snapshots.
- Service verifies the snapshots match the registered relationship before removing it, then registers exact connection restoration as transaction inverse.
- Application pre-commit removes the corresponding SLD companion in the same transaction.
- Projection-owned SLD Simple Wire connections cannot be removed through an SLD-only command.

Reconnect:
- ReconnectSimpleWireConnectionCommand captures expected endpoint A/B, replacement endpoint, end, project, activation generation and document ID.
- Service replaces exactly one Core endpoint through Network.replace_simple_wire_connection, with endpoint membership/compatibility validation and undo.
- Application pre-commit reconciles the SLD companion's semantic endpoint descriptors to the new Core endpoints while retaining presentation connection identity.
- Reconnection is electrical/topological mutation; it is not merely a route drag.

## 7. Route edit is presentation-only

There are two explicit edit handlers:
- Draft route: UpdateDraftConnectionRouteCommand updates DraftConnection.route only.
- SLD route: SetSLDConnectionRouteCommand updates SLDConnection.route and route ownership only.

SLDService._set_connection_route:
- requires the connection's layer to exist and be unlocked;
- accepts known engineer/projection ownership only;
- captures endpoint/node/Core identity and previous route/properties;
- marks edited route ownership as engineer;
- records an identity-guarded inverse;
- changes route, not source/target endpoint descriptors;
- marks SLD document modified.

Projection-owned Simple Wire deletion is prohibited through the SLD-only removal command, but route editing is allowed. This is intentional: the route is an engineer-editable projection while Core connectivity remains authoritative.

## 8. Undo/redo and transaction boundary

- Core Simple Wire commands are ReversibleCommand instances. Create inverse removes; remove inverse recreates from endpoint snapshots; reconnect inverse restores the old endpoint while checking expected new state.
- Draft connection mutations use Transaction undo snapshots with identity guards. Route and reconnect preserve the existing connection identity.
- SLD route changes use transaction-recorded inverse closures guarded by exact connection endpoint and ownership identity.
- Application.execute uses the canonical CommandManager; successful command execution invalidates validation and publishes semantic events. The pre-commit hook runs SLD reconciliation inside the originating transaction.
- If SLD companion creation/reconciliation fails, the Core mutation must roll back with it; no successful Core-only connection should be left without required persistent SLD projection.
- Command history and transaction rollback are distinct: rollback handles failed in-flight mutation; committed inverse commands support user undo/redo.

## 9. Persistence and activation

- Core SimpleWireConnection is serialized by network_serializer in Network connectivity.simple_wires, with explicit endpoint references.
- DraftConnection is serialized inside DraftNetworkCollection, including source/target descriptors, route, kind and layer.
- SLDConnection is serialized in the independent presentation document collection with independent SLD connection ID, endpoint descriptors, route, ownership, lifecycle and Core binding properties.
- On activation, SLDService.audit_simple_wire_projection checks that each bound SLD companion maps to a canonical Core connection and that endpoint identities agree.
- SLDService.reconcile_simple_wire_projection repairs missing projection-owned companions and corrects projection-owned endpoint mismatch; engineer-owned conflicts are reported rather than silently overwritten. It returns an identity-aware rollback.
- Thus current project save/reopen has three correlated records for different lifecycle stages, not one unified SLD wire record.

## 10. Why DraftNetwork removal is non-trivial

The current durable draft wire path is the only place where a wire can exist before both endpoints are Core-owned. It supports mixed draft/Core endpoints, explicit endpoint references, preflight revisions, route edit, reconnect, removal, clipboard and branch replacement.

Retiring DraftNetwork requires moving all of the following into the persistent SLD authoring document model or a document-owned typed authoring collection:
- draft connection identity and endpoint descriptors;
- draft/Core endpoint scope;
- connection kind and layer;
- route DTO and route ownership;
- snapshot/revision concurrency fence;
- preflight/validation state;
- create/route-edit/reconnect/remove/undo/redo commands;
- branch replacement and clipboard graph operations;
- promotion mapping from draft endpoint to stable Core endpoint;
- migration/activation auditing and recovery.

The SLD document must own the durable intent. Application must own validation, mutation, Core promotion and transactions. Core must own only committed electrical incidence. No SLD coordinate or route crossing can create a Core junction.

## 11. Open questions and risks

1. Route/reconnect tool invocation and UI affordances: command types and handlers exist; this trace did not fully establish all menu/gesture entry points or whether every route edit/reconnect operation is reachable consistently.
2. Committed SLD route edits: current SLDService sets route ownership to engineer even for a projection-owned wire. Verify that activation reconciliation never overwrites an engineer-owned route (it should preserve route because it only repairs endpoint identity/companion state).
3. Reconnect identity: confirm SLD companion endpoint descriptors update in same transaction and route/layer remain unchanged for both endpoints.
4. Draft-to-Core commit: confirm route, connection identity, layer and route ownership are migrated to the stable SLD connection without duplication or loss. Commit handler currently clears DraftNetwork only after prepared Core operations succeed; projection coordination needs a complete source trace.
5. Presentation revision versus topology revision: route-only edit should change presentation revision and dirty state, not invalidate electrical studies as a topology mutation. Confirm revision service classification and study cache dependency.
6. Project persistence has independent SLD, Core Network and DraftNetwork collections. The target single SLD document authoring lifecycle must preserve atomic package save/recovery and migration semantics.
7. Current SLDConnection route endpoint anchors are resolved from semantic descriptors and node geometry; ensure symbol transform changes re-render route endpoints without rewriting route bends or Core incidence.
8. Core SimpleWire service accepts TopologyEndpointReference junctions, but Application's SLD projection helper currently rejects Junction endpoints. A committed Simple Wire using a Core Junction would therefore require a dedicated persistent SLD Junction presentation contract. The WireTool path shown here creates terminal/Bus references, not Junction references.
9. SimpleWireConnectionService.create_command helper constructs command without presentation route; actual WireTool constructs command directly with route payload. Preserve the latter route path.
10. SLDService reconciliation uses deterministic presentation IDs; draft connection IDs and Core connection IDs differ and require an explicit one-to-one promotion mapping.

## 12. Status and verification boundary

Source inspected:
- ui/tools/wire_tool.py
- ui/connections/connection_preview.py
- ui/connections/connection_router.py
- core/application/commands/draft_commands.py
- core/application/draft/handlers.py
- core/application/commands/simple_wire_commands.py
- core/application/services/simple_wire_service.py
- core/application/application.py
- core/application/commands/sld_commands.py
- core/application/services/sld_service.py
- core/persistence/network_serializer.py
- core/persistence/project_persistence.py

Static source confirms transient preview, explicit endpoint descriptors, orthogonal route generation, separate draft/Core mutation paths, identity-preserving reconnect, presentation-only route editing, transactional SLD companion creation/removal/reconciliation and separate persistence. UI invocation coverage for route edit/reconnect, all undo/redo history paths, draft-commit route transfer and runtime save/reopen acceptance remain open.

No production code changed. No tests/imports/compilation/lint/CI/workflows/startup/runtime/GUI/numerical checks were run. This wire lifecycle stage remains PARTIAL.
