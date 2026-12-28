# SLD Visualisation, Projection, Drawing and Wire Audit — 2026-12-28

## Scope

Source-only review on branch `balance/engineering-workbench-continuation-2026-12-25`.

This audit is restricted to:
- visualisation and rendering;
- SLD projection and scene reconciliation;
- equipment drawing, placement and route geometry;
- electrical terminal snapping, wire preview, routing and connection rendering.

Reports, notifications, dialogs, menus and unrelated usability surfaces are out of scope.

No production code was changed. No tests, imports, compilation, startup, runtime or GUI checks were performed.

## Architecture and existing strengths observed

1. `ui/canvas/sld_canvas_projection.py` produces immutable renderer-neutral SLD snapshots from the SLD presentation model and injected read models. It keeps rendering separate from Core mutation.
2. `ui/canvas/sld_canvas_render_system.py` owns scene realization and incremental reconciliation. It resolves committed connection endpoints from canonical endpoint descriptors rather than symbol centres.
3. `ui/canvas/sld_graphics_item_factory.py` is the graphics construction boundary; it consumes projected presentation/read-model input rather than querying Application/Core state.
4. `ui/canvas/mouse_event_adapter.py` converts viewport input into scene coordinates and converts the endpoint snap radius from DIPs through the inverse view transform. It enumerates overlapping hits, rejects ambiguous terminal hits, and resolves wire identity from routed-segment distance.
5. `ui/tools/wire_tool.py` resolves explicit terminal and Bus hits to canonical endpoint identity, rejects ambiguous or unsupported hits, disables grid snapping for electrical endpoints, and performs Application draft preflight before connection commit.
6. `ui/tools/orthogonal_routing_tool.py` computes obstacle-aware route geometry against the same target snap that is passed to the shared WireTool commit path.
7. Draft connection reconciliation explicitly resolves endpoint geometry before signature comparison and removes stale draft wires when realization fails.

These are important foundations to preserve.

## Confirmed findings

### VIS-WIRE-01 — Committed wire can remain visibly stale after a route-realization failure

**Source:** `ui/canvas/sld_canvas_render_system.py`, committed-connection reconciliation around the automatic route calculation and item creation (approximately lines 1380–1515).

The renderer retains `previous_item` when a committed connection already has a realized graphics item. If automatic route calculation or subsequent graphics realization raises before a replacement item is created, the exception path records a connection failure but does not remove the prior item. The old wire can therefore remain on the scene with obsolete endpoint or obstacle geometry while the latest projection has failed.

The draft-connection path later in the same renderer explicitly removes a previous realization when endpoint resolution or recreation fails; the committed path should have an equivalent stale-geometry policy.

**Required correction:** on committed connection realization failure, remove/unregister the previous route or replace it with an explicit non-connective diagnostic presentation. Never leave an old route looking current after its projected geometry is invalid. Keep the canonical connection and endpoint identities untouched.

**Priority:** Critical for visual/topological trust.

### VIS-WIRE-02 — Simple Wire hit envelope changes apparent screen size with zoom

**Source:** `ui/sld/items/sld_connection_item.py`, `INTERACTION_WIDTH = 10.0`, `shape()` and `boundingRect()`; compare `ui/canvas/mouse_event_adapter.py` endpoint radius conversion.

Simple Wire interaction geometry is stroked at a fixed 10-scene-unit width. By contrast, terminal acquisition radius is defined in device-independent viewport pixels and converted to scene units through the inverse viewport transform. Consequently, wire hit width grows and shrinks on screen with zoom while endpoint hit radius remains approximately screen-constant.

This creates inconsistent wire-vs-terminal acquisition behaviour at different zoom levels and can make thin wires difficult to select at low zoom or excessively easy to hit at high zoom.

**Required correction:** define one explicit viewport-space interaction tolerance for wire-segment acquisition and apply it consistently through the active view transform; keep visible wire stroke width independent from its hit envelope.

**Priority:** High.

### VIS-DRAW-01 — Annotation collision handling can suppress labels entirely

**Source:** `ui/canvas/sld_canvas_render_system.py`, `_reflow_annotation_layout()` (approximately lines 1780–1845).

The reflow routine tries a finite sequence of scales (1.0 down to 0.6). If every candidate still intersects an already-occupied annotation, it restores scale 1.0 and hides the item. This prevents overlap, but it can make authored or data-derived labels disappear without a visible overflow indicator, alternate placement, leader, or discoverable expansion.

**Required correction:** preserve a deterministic visible representation for high-priority engineering annotations. Use collision-aware alternate quadrants/offsets or leader placement, and explicitly indicate when lower-priority labels are suppressed. Do not silently lose critical tags, ratings, terminal designations or diagnostic values.

**Priority:** High for drawing legibility and engineering review.

### VIS-DRAW-02 — Route-edit bend removal uses a fixed scene-space proximity threshold

**Source:** `ui/sld/items/sld_connection_item.py`, `contextMenuEvent()` (approximately lines 430 onward).

The context-menu route editor decides whether a bend is close enough to offer “Remove bend” using a fixed 14.0 scene-unit distance. Unlike endpoint snapping, this threshold is not converted from a viewport/DIP tolerance. Its apparent reach therefore changes with zoom.

**Required correction:** base bend targeting on a viewport-space tolerance converted through the current view transform, and apply the same rule to bend insertion/removal hit feedback.

**Priority:** Medium.

## Next source-review sequence

1. Trace symbol definition → symbol instance → equipment graphics factory → terminal anchor transform for every supported equipment family, including rotation and mirroring.
2. Trace the complete committed and draft scene reconciliation lifecycle: create, update, move, reconnect, delete, undo/redo, reopen, projection failure and recovery.
3. Review placement preview versus committed placement geometry and identity; ensure preview and commit resolve the same terminal and insertion geometry.
4. Review wire preview geometry versus committed route geometry, obstacle extraction, route stability, route editing and endpoint reconnection from either end.
5. Review bus attachment projection, terminal markers, CT/PT/CVT terminal geometry, phase-domain overlays and earth/neutral return drawing.
6. Review canvas coordinate transforms, zoom-independent interaction geometry, viewport fitting, symbol scale, line weights, label density and drawing-space composition.

## Validation status

Static source inspection only. The findings above are source-level conclusions, not GUI acceptance results. No runtime or visual verification is claimed.
