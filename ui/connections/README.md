# GridForge V2 — Connection Subsystem

## Purpose

`ui.connections` is the presentation/interaction subsystem for SLD connection
intent. It owns transient interaction state, presentation-terminal lookup,
structural UI validation, preview state, and renderer-neutral routing geometry.

It is **not** an electrical topology authority and it does not synchronize
Core objects directly.

## Authoritative V2 connection path

```text
SLD Tool
    ↓
SnapResult
    ↓
EndpointIdentityAdapter
    ↓
canonical EndpointReference
    ↓
immutable Application Command
    ↓
Application.execute()
    ↓
Application CommandManager
    ↓
Application Service
    ↓
Core Network / Topology
    ↓
semantic event
    ↓
Application ReadModel / SLD projection
    ↓
Canvas
```

The Application layer is the sole UI-to-Core mutation boundary. Core owns
authoritative electrical identity, equipment, persistent terminals, endpoint
resolution, electrical connection state, topology, and electrical validation.

## Public API

The implemented public connection-layer API is:

```python
from ui.connections import (
    Connection,
    ConnectionPreview,
    ConnectionRouter,
    ConnectionValidator,
    TerminalResolver,
)
```

There is no current `TopologyAdapter` or `ConnectionManager` production
component in this package.

## Components

### Connection

`Connection` is a logical UI connection abstraction. It may represent
connection intent and presentation metadata, but it is not the Core electrical
network database.

It must not:

- resolve or mutate Core objects;
- calculate electrical quantities;
- own Qt graphics objects;
- replace the canonical Application commands.

Committed electrical connectivity remains an Application command concern.

### ConnectionPreview

`ConnectionPreview` is the common transient logical state abstraction used
by interactive connection tools.

It contains only non-persistent interaction data:

- source endpoint intent;
- target endpoint intent;
- cursor position;
- validity;
- validation reason;
- commit readiness.

It contains no Qt objects, renderer state, Core objects, or persistent
electrical state.

Concrete tools may retain presentation-only geometry handles needed to render
a preview. They must not maintain a second logical endpoint/preview state.

### ConnectionValidator

`ConnectionValidator` performs UI-level structural checks such as terminal
existence, self-connection rejection, same-equipment rejection, and duplicate
connection detection.

It does not perform electrical analysis and does not mutate Core.

### TerminalResolver

`TerminalResolver` resolves presentation terminal registrations for UI
structural checks. It is not the authoritative Core terminal identity system.

### ConnectionRouter

`ConnectionRouter` calculates renderer-neutral presentation geometry.
`ConnectionRouter` calculates deterministic scene-space orthogonal paths using an A* search over a rectilinear visibility grid. It expands equipment bounds by the requested clearance, penalizes bends, and can prefer paths that avoid crossing existing realized routes. A blocked or invalid path raises `ValueError`; callers must not silently substitute a straight segment.

`SLDCanvasRenderSystem` consumes this router when realizing connections whose route ownership is `auto`. `OrthogonalRoutingTool` reuses the same router for a live, transient pointer-driven path preview. Its 5-logical-pixel clearance is converted to scene units using the active view scale.

The router returns presentation geometry only. It never owns Core topology, commands, persistence, endpoint identity, or Qt scene objects. The tool commits only through the existing `WireTool` Application command path after a stable electrical target has been acquired; preview geometry itself is never saved.

## Electrical asset versus connectivity terminology

These names describe two different concepts and must not be used interchangeably:

- **Transmission Line (asset)** — a Core `Line` branch with its own terminals and engineering model (R/X, shunt susceptance, rating, conductor data). Its uncommitted authoring representation is `DraftEquipment(equipment_type="line")`.
- **Power Cable (asset)** — a Core `Cable` branch with its own terminals and cable engineering model (length, ratings, sequence parameters, conductor data). Its uncommitted authoring representation is `DraftEquipment(equipment_type="cable")`.
- **Simple Wire (direct connection)** — a topology relationship between two valid endpoints. It has no line/cable impedance or conductor model. A committed relationship is a Core `SimpleWireConnection`.
- **Draft Simple Wire** — the same Simple Wire relationship while held in Application-owned `DraftNetwork` as `DraftConnection(connection_kind="simple_wire")`. Draft is lifecycle/ownership state, not a separate electrical type.

`WireTool` creates a Simple Wire relationship. When an endpoint belongs to draft equipment, it writes a `DraftConnection`; when both endpoints are already committed Core endpoints, it uses the Core Simple Wire command/service path. The aggregate DraftNetwork commit converts accepted draft relationships into Core connectivity.

LineTool and CableTool are equipment placement tools, not alternative graphical wire tools. They create modeled assets whose own terminals participate in the electrical network.

Route bends, preview paths, layers and rendered strokes are presentation metadata only. A drawn stroke is not electrical topology until its Application command succeeds.

See `docs/architecture/SLD_ELECTRICAL_CONNECTION_TERMINOLOGY.md` for the canonical glossary, lifecycle and invariants.

## Identity boundary

Presentation `EquipmentTerminal.terminal_id` is not promoted to Core
identity.

The canonical terminal reference is represented by:

```text
EndpointReference(
    equipment_type,
    equipment_id,
    terminal_role,
)
```

The UI connection subsystem does not create a second endpoint identity model.

## Qt and Core boundaries

The logical connection package remains Qt-independent and does not import
concrete Core network objects.

It does not own:

- `QGraphicsScene`;
- `QGraphicsView`;
- `QGraphicsItem`;
- renderers;
- viewport state;
- electrical topology;
- persistence of preview state.

## Historical migration note

The former `ui.topology.TopologyValidator` subsystem and the retired
`ui.equipment.connection*` architecture are historical migration residue,
not current V2 production APIs. Historical audit evidence may continue to
refer to those names, but current production documentation must not present
them as active components.

The V2 connection subsystem deliberately does **not** introduce a
`TopologyAdapter` to satisfy historical documentation. The existing
EndpointIdentityAdapter → EndpointReference → Application command boundary is
the authoritative synchronization boundary.
