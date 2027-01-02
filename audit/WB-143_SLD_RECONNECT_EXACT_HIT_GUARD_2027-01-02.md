# WB-143 — SLD closeout: exact reconnect hit guard and contribution reconciliation

Date: 2027-01-02
Canonical branch: `balance/engineering-workbench-continuation-2026-12-25`

## Contribution reconciliation

The following Madhuri-authored SLD contributions were fetched and compared with the current #2022 source. The candidate branches are materially behind the current continuation branch; only exact compatible deltas could be considered.

- **#2149 — authoritative render diagnostic equipment type:** the current `ui/canvas/sld_canvas_render_system.py` already resolves `node.read_model.element_type` first and uses the persisted property only as a compatibility fallback. No source delta required.
- **#2150 — actionable render diagnostics:** current renderer and shared Inspector runtime binding already expose structured diagnostics. No compatible new delta identified.
- **#2151 — selected-equipment render diagnostics in Inspector:** current `CanvasComposer` binds the renderer diagnostics provider into the existing Properties Inspector; no wholesale composition-root replacement is safe or required.
- **#2152 — draft symbol mirroring:** current `ui/canvas/graphics_view.py` already exposes single-symbol mirror actions and persists draft `mirror_x`/`mirror_y` via `UpdateDraftEquipmentCommand`; committed-symbol and draft-anchor transforms remain presentation-owned. No duplicate copy.
- **#2154 — terminal-anchor geometry audit:** audit evidence confirms terminal-role parity and common symbol/anchor transforms, but explicitly does not prove geometric endpoint coincidence or approve IEC symbol geometry. No invented geometry-review approval or Core topology change.
- **#2203 — annotation suite / WB-110 / WB-111:** current #2022 source already contains live-measurement and nameplate annotation projection, annotation profile/category/legend and density/reflow support, plus the existing editor callback ownership foundations. The PR is a cumulative branch 25 commits ahead but 777 behind current continuation; no wholesale copy.
- **#2215 — WB-2203 source reconciliation:** audit-only file; no SLD source delta.
- No PR was merged or closed. The candidates remain available with their original branch histories.

## Reconnect source finding

`SelectTool._reconnect_snap()` already:
- resolves explicit equipment/draft terminal hits through exact typed snap APIs;
- resolves explicit Bus hits through the exact Bus attachment API;
- rejects ambiguous terminals and unresolved explicit Bus/terminal hits;
- uses project, activation-generation and SLD-document fences before command execution;
- routes committed and draft wire reconnect through their canonical Application commands and verifies committed endpoint read-back.

A remaining unsafe fall-through existed after those branches: an explicit non-endpoint hit (equipment body, connection or wire segment) could reach the global nearest-object snap resolver. A nearby unrelated terminal could therefore be selected even though the engineer had explicitly hit a different canvas object.

## Source correction

Updated `ui/tools/select_tool.py::_reconnect_snap()`:
- after exact terminal and Bus handling, only `CanvasHitKind.NONE` (empty canvas) may proceed to the general object-snap resolver;
- explicit NODE (non-Bus), CONNECTION, SIMPLE_WIRE_SEGMENT and any other non-endpoint hit now fail closed;
- exact terminal and Bus attachment branches are unchanged;
- no Core identity, endpoint reference, route geometry, connection topology, command contract or selection authority was changed.

This is a UI hit-target disambiguation correction; the canonical Application reconnect commands remain the sole mutation path.

## Status and limits

- **WB-143 source increment implemented:** explicit non-endpoint hit rejection in reconnect snapping.
- **SLD reconnect remains PARTIAL / ACCEPTANCE PENDING:** source paths cover both source/target ends for committed and draft Simple Wires, but all supported endpoint permutations, direct/orthogonal/manual route preservation, stale/ambiguous/foreign cases, undo/redo and project save/reopen require authorized acceptance.
- SLD insertion combinations, CT first/middle/last, PT/CVT shunt/secondary arrangements, earth/neutral topology and all-family placement remain tracked separately; no completion claim is made here.
- Terminal-role parity is not geometric coincidence evidence. All symbol variants remain unapproved until independent source/geometry evidence is supplied.
- No tests, imports, compilation, lint/type checks, CI/workflows, startup, runtime, GUI, numerical, accessibility or engineering acceptance checks were run.
