# SLD Drawing Study — Equipment Movement, Symbol Transforms and Wire Attachment
Date: 2026-12-28
Parent: audit/SLD_DRAWING_ACTIVITY_HOW_WHY_STUDY_2026-12-28.md
Related: audit/SLD_TERMINAL_IDENTITY_SNAPPING_ENDPOINT_STUDY_2026-12-28.md; audit/SLD_WIRE_CREATION_ROUTING_RECONNECTION_PERSISTENCE_STUDY_2026-12-28.md
Status: PARTIAL — static source trace of SelectTool move/group-transform paths, SLDService transactional mutations, endpoint resolver, committed/draft renderer route refresh and SnapSystem spatial-index subscriptions. Single-symbol rotation UX and end-to-end runtime acceptance remain open.
Branch: balance/engineering-workbench-continuation-2026-12-25

## 1. Main finding

Wire attachment is semantic, not coordinate-owned. Every persistent SLD connection retains endpoint descriptors (equipment ID + terminal role, or Bus ID + attachment ID). The renderer resolves those descriptors against the current realized symbol snap points on each canvas synchronization. Therefore equipment movement/rotation/mirroring changes endpoint coordinates without changing connection identity or Core incidence.

The rendering pipeline explicitly includes resolved source/target positions in its connection signature. A moved/rotated endpoint therefore invalidates the old visual connection and causes the route projection to be rebuilt. The previous visible wire is removed if endpoint resolution fails, rather than left at obsolete coordinates.

## 2. Equipment drag movement

Source: ui/tools/select_tool.py.

- Drag movement is transient until mouse release. The gesture records scene-space press position and computes a translation delta.
- The delta is snapped as a vector, not by snapping the absolute pointer endpoint. This avoids fractional offsets caused by arbitrary press coordinates.
- Selected IDs are resolved against committed SLD nodes and active document DraftNetwork equipment.
- A committed equipment selection becomes SetSLDNodePositionsCommand with stable SLD node IDs and updated positions.
- A draft equipment selection becomes UpdateDraftEquipmentCommand with updated placement and document ID.
- Mixed committed/draft selection becomes one MoveSelectionBatchCommand containing both command families and document scope.
- Any unresolved selected identity cancels the complete move. Locked layers reject mutation.
- For Core-only selected nodes, one SetSLDNodePositionsCommand is submitted. For mixed/draft movement, the aggregate MoveSelectionBatchCommand is used.

Why: mouse motion should not continuously mutate persistent state. The final translation is one undoable Application command. The all-or-nothing selection rule avoids silently moving only part of a selected group.

## 3. Group rotation, scale and mirror

Source: ui/tools/select_tool.py; ui/sld/selection_transform.py; core/application/services/sld_service.py.

- Group transform preflight resolves every selected node and its renderer-neutral SymbolBase snapshot. Any stale/unresolved member rejects the entire selection.
- Transform pivot is either explicitly picked or derived from the union of selected symbol scene bounds (fallback: node-position bounds).
- Each node position is transformed around the common pivot; symbol rotation, scale and mirror properties are updated in the same payload.
- Horizontal/vertical mirror updates symbol mirror property and rotation sign to match the graphics transform order.
- SetSLDNodeTransformsCommand carries every node's new position and presentation DTO.
- SLDService validates target layers and all prepared presentation data before mutation; records one inverse journal entry for the entire transform; applies positions and symbol presentations; marks position/symbol ownership as engineer; marks document modified.
- Undo validates every node's identity and exact expected live state before restoring any node. The inverse is all-or-nothing.
- Current SelectTool group-transform entry point requires at least two resolvable selected nodes. Single-symbol transform UX is not established by this path and remains an audit item.

No Core equipment object or electrical terminal role is mutated by these presentation transforms.

## 4. Shared terminal transform contract

Sources: ui/items/equipment_item.py; core/application/services/sld_endpoint_geometry.py; ui/sld/sld_endpoint_resolver.py.

- EquipmentItem applies mirror reflection, uniform scale, rotation and translation to the symbol graphics item.
- Terminal anchors are mapped through the same active graphics transform as the rendered symbol. snap_points() therefore moves terminal marker coordinates with the symbol.
- Renderer-independent transform_local_anchor implements the same transform order: reflection → scale → rotation → translation.
- SLDEndpointResolver finds the realized node by stable SLD node ID, verifies the equipment/Bus identity, then resolves exactly one matching terminal role or Bus attachment ID.
- It returns document/scene coordinates. It does not apply viewport zoom or device-pixel scaling.
- Ambiguous, missing or mismatched endpoint anchors raise an error; the renderer withholds the connection instead of choosing a nearby coordinate.

Why: a terminal's identity is stable while its position is derived from the symbol's current presentation transform.

## 5. Committed wire refresh and route ownership

Source: ui/canvas/sld_canvas_render_system.py.

For every committed SLD connection:
1. Renderer resolves source and target endpoint descriptors against current realized node graphics.
2. It includes resolved endpoint positions in the connection render signature. This catches movement/rotation/mirror even if endpoint IDs and equipment centres are unchanged.
3. If signature changed, renderer resolves route geometry again and recreates the connection item.
4. Automatic route ownership: ConnectionRouter recomputes a collision-aware orthogonal route around current non-endpoint symbol bounds, using other realized routes as soft costs. This changes only the rendered route; it does not mutate SLD route DTO or Core connectivity.
5. Engineer route ownership + orthogonal mode: persisted intermediate bends are retained. Renderer adds transient elbow points between moved endpoint anchors and the first/last authored bends so endpoint segments remain orthogonal. Persisted bends are not rewritten.
6. Engineer route ownership + manual mode: authored intermediate bends are retained as authored; no orthogonal-elbow guarantee is applied by this branch. Endpoint movement may stretch the first/last segments. This is a deliberate policy gap requiring an explicit product decision.
7. If endpoint resolution fails, stale previous connection graphics are removed and a diagnostic is recorded.

Thus auto routes adapt to layout, while engineer-owned orthogonal routes preserve authored bends and adapt only their endpoint joins.

## 6. Draft wire refresh

Source: ui/canvas/sld_canvas_render_system.py.

- Draft endpoints resolve from DraftEndpointReference against realized draft or committed nodes.
- Draft connection render signature includes resolved source/target scene positions and layer state.
- If a draft equipment node moves but endpoint identity remains the same, the changed endpoint positions invalidate the render signature and the draft connection is rebuilt.
- If endpoint resolution/recreation fails, the previous draft wire realization is removed to avoid stale geometry.
- This is the key behavior that must be preserved when DraftNetwork connections migrate into the persistent SLD document authoring model.

## 7. Spatial snap index and geometry invalidation

Source: ui/core/snap_system.py; ui/core/spatial_index_2d.py; ui/items/equipment_item.py.

- SnapSystem.register_item subscribes to EquipmentItem.position_changed and geometry_changed.
- On either signal, it calls refresh_item(), recomputing the item's spatial-index entry and terminal-anchor-expanded bounds.
- EquipmentItem emits position_changed on ItemPositionHasChanged and geometry_changed on ItemTransformHasChanged.
- The spatial index is a broad-phase accelerator only. SnapSystem still resolves exact semantic terminal/Bus candidates and rejects ambiguity.
- This means movement, rotation, scale and mirror are intended to refresh endpoint acquisition geometry without changing endpoint IDs.

## 8. Transaction, dirty state and projection refresh

- SetSLDNodePosition(s) and SetSLDNodeTransforms are Application commands handled by SLDService.
- Each command registers inverse state and marks the persistent SLD document modified.
- SetSLDNodePositions applies the batch through a shared caller transaction; if any child operation fails, the transaction journal can restore prior positions.
- SetSLDNodeTransforms uses one inverse entry and validates the entire inverse set before restoring, preventing partial group rollback.
- SLDUpdateCoordinator refreshes the canvas after SLDPresentationChanged events; renderer then re-resolves endpoint geometry and regenerates dependent routes.
- DraftChanged events refresh the draft projection and canvas only when the event document matches the active document; background document changes do not redraw the wrong active canvas.
- The route is not independently rewritten by a node move. Endpoint geometry is derived again from the changed node presentation.

## 9. Reconnection is not movement

SelectTool supports explicit reconnect mode for draft and committed Simple Wire:
- select a wire, arm reconnect, choose source or target, snap to a new canonical endpoint, and submit ReconnectDraftConnectionCommand or ReconnectSimpleWireConnectionCommand.
- Project ID, activation generation and document ID are fenced.
- Expected old endpoints are included to reject stale state.
- Core reconnect is read back after commit; UI warns not to retry the electrical mutation if projection refresh/read-back fails.
- The opposite endpoint and connection identity remain stable.
- Reconnection changes electrical incidence; moving equipment does not.

## 10. Migration implications for the single persistent SLD authoring lifecycle

The target persistent SLD document must own:
- node position and full renderer-neutral symbol transform;
- stable endpoint descriptors;
- wire route points and route ownership;
- document/layer identity;
- authored vs automatic route policy;
- command history/undo snapshots for group transforms and movement;
- a projection invalidation contract that recomputes terminal anchors and attached route geometry;
- endpoint resolution diagnostics when a symbol contract changes or terminal anchor disappears.

Application remains responsible for atomic multi-node transforms, layer/identity checks, undo/redo and authoring/Core promotion. Core connectivity remains untouched by all presentation transforms.

When moving away from DraftNetwork, preserve its current geometry-signature behavior for incomplete wires: endpoint coordinates must participate in projection invalidation even though endpoint identities do not change.

## 11. Open questions / risks

1. Single-symbol rotation/scale/mirror: group transform path requires at least two nodes. Find the canonical single-symbol UI command path and ensure it uses the same transactional SLD transform contract.
2. Manual route policy: when equipment moves, should manual route's first/last segments stretch, receive transient elbows, or should the engineer be prompted to reshape? Current renderer only adds transient elbows for orthogonal mode.
3. Automatic route determinism and route ordering: committed connections are sorted by stable connection ID; validate that this remains stable across large drawings and document reopen.
4. Transform order parity: graphics transform and renderer-independent transform helper must remain mathematically identical, especially for non-zero rotation plus mirrors and scale.
5. Spatial index subscriptions: verify all symbol realization/replacement paths unregister/re-register listeners correctly; ensure no stale signal subscription retains removed graphics items.
6. Node position commands currently update SLD node presentation only. Verify this is the intended single source of truth for committed equipment symbol location and no competing Core equipment coordinate is used by studies or export.
7. Group transforms only include selected nodes that resolve through canonical SLD model. Draft equipment group transforms are not included by _selected_transform_nodes; mixed Core/draft group rotation/scale/mirror remains unsupported or unverified.
8. Runtime acceptance remains necessary for route behavior at all zoom levels, non-uniform transforms, mirror+rotation, and large selection batches.

## 12. Status and verification boundary

Source inspected:
- ui/tools/select_tool.py
- ui/sld/selection_transform.py
- ui/sld/sld_controller.py
- core/application/sld_command_handlers.py
- core/application/services/sld_service.py
- ui/items/equipment_item.py
- core/application/services/sld_endpoint_geometry.py
- ui/sld/sld_endpoint_resolver.py
- ui/canvas/sld_canvas_render_system.py
- ui/events/sld_update_coordinator.py
- ui/core/snap_system.py
- ui/core/spatial_index_2d.py
- ui/sld/sld_route_edit_controller.py

Static source confirms semantic endpoint attachment, movement/transform command paths, transactional group transform, route re-resolution, auto/manual ownership distinction, draft route geometry invalidation and spatial snap index refresh subscriptions. Single-symbol transform UI, manual route policy, all projection lifecycle cleanup and runtime acceptance remain open.

No production code changed. No tests/imports/compilation/lint/CI/workflows/startup/runtime/GUI/numerical checks were run. Status PARTIAL.


## 13. 2026-12-28 — VIS-DRAW-05 draft Bus attachment transform correction

A source re-trace identified a draft-only transform duplication. CreationDraft writes its orientation into presentation state; DraftSLDProjection also exposes that value as DraftSLDCanvasNode.rotation; DraftPresentationFactory passes the node rotation to SymbolPreviewItem, which applies it as the parent graphics transform. The Bus-specific attachment definition was independently reading the same presentation orientation before mapToScene() applied the parent transform, so draft Bus attachment markers and snap points received the orientation twice.

Correction: SymbolPreviewItem now builds Bus attachment geometry in local coordinates by preserving geometry dimensions/cardinality while neutralizing the definition's orientation fields. The existing parent transform applies the rotation once to both symbol and attachment coordinates. Both marker creation and snap_points() share this resolver. The committed BusItem and PresentationBootstrap paths remain unchanged: they source Bus geometry from SLDNode.properties and combine it with the separately persisted SymbolBase transform.

Status: source correction only. Validate draft preview → persistent authoring Bus → committed Bus at 0°, 90°, 180°, 270°, non-default Bus span/cardinality, scale/mirror combinations, and wire attachment to each boundary. No tests/imports/compilation/CI/workflows/startup/runtime/GUI/numerical checks were run.
