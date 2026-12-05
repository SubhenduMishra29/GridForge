# EJ-FTR-001 — J04 SLD-to-Core Connectivity Source Trace (8I-23)

**Date:** 2026-12-05  
**Register:** 8I-21 / EJ-FTR-001  
**Repository:** `SubhenduMishra29/GridForge`  
**Implementation baseline:** `main`  
**Scope:** Existing committed SLD equipment → SnapSystem → endpoint identity → WireTool → Application command → Core Simple Wire → SLD companion projection → derived topology  
**Method:** Current-main static source inspection. No application launch, GUI interaction, runtime topology experiment, tests or CI were performed.

---

## 1. Result

The source contains a coherent canonical connection path for committed equipment:

`SnapResult` → `EndpointIdentityAdapter` → `EndpointReference` → `WireTool` → `CreateSimpleWireConnectionCommand` → `Application.execute()` / `SimpleWireConnectionService` → `Network.add_simple_wire_connection()` → transaction-coordinated SLD companion → derived `TopologySnapshot`.

The path explicitly distinguishes:
- committed Core equipment endpoints from draft endpoints;
- Bus attachment references from equipment terminal references;
- Core connection identity from persistent SLD presentation identity;
- Simple Wire connectivity from Line/Cable equipment;
- connectivity relationships from derived switching-aware topology.

This is substantial **static source evidence**, not proof that an engineer can successfully create and inspect the required bus-breaker-bus arrangement in the running application. J04 remains PARTIAL pending runtime/GUI acceptance.

## 2. Trace by layer

| Layer | Current-main source | Static evidence |
|---|---|---|
| SLD interaction | `ui/tools/wire_tool.py` | Captures first and second object snaps; creates transient preview; rejects same-equipment terminal pair; reports feedback; dispatches only after both endpoints are resolved |
| Snap identity | `ui/core/snap_system.py` | `SnapResult` carries object identity, terminal identity, Bus identity and Bus attachment identity as separate fields |
| Identity adapter | `ui/tools/endpoint_identity_adapter.py` | Converts committed Bus snap to `EndpointReference.bus(bus_id, attachment_id)`; terminal snap resolves equipment + terminal role and does not promote UI terminal ID into Core identity |
| Command | `core/application/commands/simple_wire_commands.py` | `CreateSimpleWireConnectionCommand` holds immutable endpoint references and connection identity; inverse command preserves endpoint snapshots |
| Application service | `core/application/services/simple_wire_service.py` | Normalizes endpoints; validates terminal and Bus membership against active Network; checks terminal compatibility; constructs Core relationship; registers transaction undo |
| Core aggregate | `core/network/network.py` | Validates every endpoint against the owning Network before mutation; delegates duplicate/incidence checks to ConnectivityStore; invalidates derived topology after successful mutation |
| Connectivity index | `core/network/connectivity.py` | Rejects identical endpoint, duplicate connection ID and duplicate endpoint pair; equipment terminals remain single-connection; Bus attachments support multi-valued incidence |
| SLD companion | `core/application/application.py`, `core/application/services/sld_service.py` | Application pre-commit hook creates SLD companion connection in the same transaction and preserves separate Core/presentation identities |
| Derived topology | `core/network/topology.py` | Rebuild resolves Simple Wire components, physical terminal-to-Bus attachments and switching boundaries; breaker conduction is evaluated separately from wire traversal |

## 3. Bus → breaker → Bus semantics

For the acceptance fixture:

- Bus-A attachment → Breaker terminal 1
- Breaker terminal 2 → Bus-B attachment

The source-level model supports two distinct Simple Wire relationships. The breaker itself remains a switching boundary; it is not replaced by a direct Bus-A ↔ Bus-B Simple Wire.

In `TopologyManager._build()`:
1. `ConnectivityResolver` resolves connected Simple Wire/Junction components.
2. The zero-impedance connectivity graph is constructed from terminal and Bus attachment identities.
3. Physical terminal attachments are resolved through `ElectricalBoundaryResolver`.
4. Switching boundaries are processed separately; when the breaker boundary is conductive and has an opposite terminal, the two attached Buses are joined in derived topology.
5. A non-conductive/open breaker does not contribute that switching-boundary edge.

This is the intended architectural separation: a wire connects an endpoint to a breaker terminal; the breaker operating state determines whether the two sides conduct. It is **not** yet runtime evidence that the SLD tool chooses the intended two terminal anchors or that the rebuilt topology reflects the expected breaker state in the actual application.

## 4. Failure and transaction behaviour visible in source

- WireTool explicitly rejects two terminals owned by the same equipment before command execution and reports a user-facing reason.
- `SimpleWireConnectionService.create_command()` normalizes both endpoint wrappers before checking identity equality.
- Core endpoint membership and compatibility are validated before ConnectivityStore mutation.
- ConnectivityStore performs duplicate and endpoint incidence validation before adding/indexing the relationship; its index operation has rollback protection if indexing fails.
- The Simple Wire service records an inverse operation on the current transaction after Core creation.
- Application pre-commit creates the SLD companion before transaction commit. A failed companion projection raises and is expected to cause the enclosing command transaction to roll back both Core and presentation changes.
- Topology is invalidated after successful connection mutation and rebuilt through the Network-owned lifecycle.

These contracts are source-visible. Their failure propagation and actual rollback outcome remain unexecuted in this audit.

## 5. Requirement status update

| Requirement | Evidence status | Reason |
|---|---|---|
| EJ-CON-001 equipment terminal to Bus | PARTIAL — source path present | Bus attachment identity and terminal resolution are implemented; UI/runtime attachment not exercised |
| EJ-CON-002 Bus → breaker → Bus | PARTIAL — topology semantics source-present | Separate terminal relationships and switching-boundary topology are present; no live fixture has been constructed |
| EJ-CON-003 multi-equipment feeder chains | PARTIAL — generic path present | Canonical connection service is generic; a multi-object feeder chain has not been created and traced in the application |
| EJ-CON-004 same-equipment self-connection rejection | PARTIAL — source guard present | WireTool and Core both reject invalid endpoint identity; visible GUI feedback/atomic state preservation not observed |
| EJ-CON-005 connectivity trace | NOT YET ASSESSED | No complete user-facing path trace workflow was demonstrated |
| EJ-CON-006 topology diagnostics | NOT YET ASSESSED | Core validation/index checks exist; engineer-facing diagnostic navigation and remediation not established |

## 6. Remaining acceptance gaps

1. **Snap/anchor usability:** confirm terminal markers are visible, distinct, correctly located and reliably selectable for breaker terminal 1 vs terminal 2.
2. **Bus attachment usability:** confirm each Bus attachment snap produces the intended stable attachment ID and that multi-branch attachment does not select the wrong point.
3. **WireTool lifecycle:** confirm first click starts preview, second click commits, invalid second click preserves a recoverable state, Escape cancels, and successful commit clears preview.
4. **Application transaction:** confirm Core relationship and SLD companion either both commit or both roll back.
5. **Topology:** rebuild with breaker closed and open; confirm Bus-A and Bus-B are connected only when the breaker is conductive.
6. **No bypass:** inspect canonical connection records and topology provenance to ensure no unintended direct Bus-A ↔ Bus-B relationship exists.
7. **Persistence:** save, close and reopen; compare exact endpoint references, Core connection IDs, SLD companion IDs, Bus attachment IDs and breaker state.
8. **Negative case:** attempt same-breaker terminal 1 → terminal 2 Simple Wire; confirm user-visible rejection and unchanged Core/presentation state.

## 7. Defect disposition

No new implementation defect is confirmed from this static trace. Do not change the connectivity model merely to satisfy an unexecuted scenario. The Core path already has explicit endpoint, duplicate, incidence and switching-boundary contracts. The unresolved question is whether the integrated SLD authoring workflow and persistence lifecycle fulfil them in a running project.

Historical audit entry `GF-SLD-CANVAS-045` records the committed/draft WireTool path as remediated with runtime verification deferred. `GF-MASTER-0067` records terminal identity and connection presentation as statically closed with runtime verification deferred. Those statuses are consistent with this bounded source result; they do not satisfy the engineer-journey acceptance scenario.

## 8. Next execution task

Run the continuous J00–J04 reference project in the application when the runtime environment is available:

1. create one source, one 33/11 kV transformer, Bus-A, Bus-B, one bus-coupler breaker and one outgoing motor feeder;
2. create the two bus-coupler Simple Wires through visible SLD terminal/Bus attachment snaps;
3. inspect Core connection records and derived topology with breaker open and closed;
4. attempt an invalid same-equipment wire and verify no partial state;
5. save, close, reopen and compare identities and relationships.

Do not resume the isolated Inspector audit before this electrical backbone acceptance. Do not close issues or mark J04 Verified based on this source report.

**Disposition:** J04 static connection path traced; functional/runtime acceptance outstanding; no code correction or issue closure made.
