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


## Pass 2 — equipment projection, symbol transforms and placement

### Confirmed positive contracts to preserve

1. **Canonical equipment terminal anchors:** `EquipmentFactory` reconciles the equipment creation terminal contract against the selected `SymbolDefinition`, and constructs local terminal positions from that definition. `EquipmentItem` creates terminal markers from the equipment's canonical terminal objects and maps them through the same graphics transform as the symbol. This is the correct separation: local symbol geometry is presentation data; terminal role/identity remains canonical.
2. **Preview transform parity foundation:** `SymbolPreviewItem` and committed `EquipmentItem` both apply mirror transforms, scale and rotation to the parent symbol item. Draft snap points and terminal markers use `mapToScene()`, so their coordinates follow the displayed preview transform rather than a separately calculated approximation.
3. **Bus attachment geometry:** `SLDBusPresentationDefinition` is renderer-neutral and supplies deterministic attachment positions. Draft preview markers and snap points use the same definition; committed `BusItem` exposes canonical attachment IDs and maps local attachment positions to scene coordinates.
4. **Selection transforms:** `prepare_selected_symbol_transforms()` validates the full selection and constructs renderer-neutral presentation payloads before mutation. This is a sound preflight boundary; retain all-or-nothing selection behaviour.
5. **Projection degradation:** `SLDCanvasProjection._project_node()` isolates a malformed presentation or unavailable/mismatched Application read model to the affected node rather than aborting the whole snapshot. The renderer has explicit degraded presentation handling. Preserve this isolation while ensuring stale geometry is never mistaken for a current valid projection.

### VIS-DRAW-03 — Preview/committed transform parity is not yet proven end-to-end

**Sources:** `ui/tools/model_placement_tool.py`, `ui/canvas/draft_presentation_factory.py`, `ui/canvas/symbol_preview_item.py`, `ui/canvas/sld_graphics_item_factory.py`, `ui/items/equipment_item.py`, and `ui/items/bus_item.py`.

The preview path is built from `CreationDraft.orientation` plus `CreationDraft.preview_state`; committed rendering is built from the persisted `SymbolBase` instance and, for Bus, a presentation definition sourced from node properties. The symbol items share a transform strategy, but the complete mapping from draft orientation/preview state to the persisted SymbolBase and Bus presentation payload is not established by the inspected call sites alone.

This is a required parity verification, not a confirmed defect. A mismatch would cause an engineer to place equipment or acquire a terminal against geometry that moves when the draft is committed.

**Required verification/correction:** define one canonical renderer-neutral presentation transform payload for preview and committed projection. Verify identical origin, local anchor coordinates, mirror axes, scale, rotation, bus span/orientation and attachment positions before and after commit. Compare preview and committed endpoint scene coordinates, not screenshots alone.

**Priority:** Critical acceptance gate for placement and connection correctness.

### VIS-DRAW-04 — Symbol primitive bounds and actual painted extents need catalogue-wide reconciliation

**Sources:** `ui/items/equipment_item.py` and `ui/canvas/symbol_preview_item.py`.

The committed and preview symbol items use the catalogue definition's width/height as their item bounds while painting each primitive from its own coordinates. The inspected code validates primitive fields and positive dimensions but does not, in these item classes, establish that every line endpoint, rectangle, circle and text rectangle lies within the declared symbol bounds (including stroke expansion).

This is not proof that current catalogue entries are out of bounds. It identifies a missing acceptance check at the renderer/catalogue boundary: undersized bounds can clip drawing, distort selection/hit geometry, and cause placement/overlap calculations to disagree with visible ink.

**Required verification/correction:** validate the union of primitive paint bounds against the declared symbol bounds for every catalogue symbol, including pen-width expansion and text bounds. Either correct catalogue dimensions/coordinates or derive a safe canonical local bound. Use the same bound for preview, committed drawing, selection and collision calculations.

**Priority:** High.

### VIS-DRAW-05 — Bus preview and committed attachment geometry need explicit parity acceptance

**Sources:** `ui/canvas/symbol_preview_item.py`, `ui/sld/bus_presentation.py`, `ui/canvas/sld_graphics_item_factory.py`, and `ui/items/bus_item.py`.

Both paths derive attachment IDs as `attachment-N` and map local attachment coordinates into scene coordinates. The draft path obtains its bus definition from draft presentation state; committed rendering obtains the definition from projected node properties and applies the persisted symbol-instance transform. The implementation has a strong shared geometry foundation, but the mapping between the two input payloads and the independent orientation/rotation fields must be verified for rotated and mirrored buses.

**Required verification:** for each attachment ID, compare preview and committed scene coordinates at default, rotated, mirrored, scaled and non-default span/count configurations. Confirm bus endpoint geometry, attachment count, hit markers, snap registry entries and wire endpoints all agree.

**Priority:** Critical acceptance gate for Bus feeder placement.

## Updated implementation order

1. Establish a shared preview/commit transform and geometry contract; verify equipment and Bus endpoint parity.
2. Correct committed-wire stale-realization handling (VIS-WIRE-01).
3. Make wire and bend interaction tolerances viewport-stable (VIS-WIRE-02 and VIS-DRAW-02).
4. Validate symbol catalogue primitive extents against declared bounds (VIS-DRAW-04).
5. Replace silent critical-label suppression with deterministic alternate placement/overflow behaviour (VIS-DRAW-01).
6. Continue through CT/PT/CVT, Bus–Breaker–Bus and multi-feeder drawing journeys, including endpoint reconnection and save/reopen projection recovery.

No new production-code defect is asserted for transform parity, Bus parity or primitive bounds until the catalogue and command serialization paths are traced completely.


## VIS-WIRE-01 implementation follow-through — 2026-12-28

**Source correction applied:** in ui/canvas/sld_canvas_render_system.py, the committed-connection realization exception path now retires the previous committed connection realization through the existing _remove_realized() lifecycle before recording the current realization failure diagnostic. The old route is no longer left visible as if it represented the latest endpoint/obstacle projection after replacement fails. Canonical connection identity, endpoint descriptors and Core topology are untouched. The existing cleanup helper hides the item first and retains ownership for cleanup retry if an unregister/detach step fails.

**Verification:** source fetch-back only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI or numerical checks were run. Forced route failure, cleanup retry and recovery on the next successful projection remain unverified.
