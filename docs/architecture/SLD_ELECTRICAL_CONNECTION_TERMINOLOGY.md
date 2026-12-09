# SLD electrical asset and connection terminology

This is the canonical terminology contract for the GridForge V2 SLD.

## Four terms, two concepts

| Term | Meaning | Authoritative representation |
|---|---|---|
| **Transmission Line** | A modeled electrical branch asset with series/shunt electrical parameters, ratings and optional conductor data | Core `Line`; during authoring: `DraftEquipment(equipment_type=line)` |
| **Power Cable** | A modeled cable branch asset with physical length, ratings, sequence parameters and optional conductor data | Core `Cable`; during authoring: `DraftEquipment(equipment_type=cable)` |
| **Simple Wire** | A direct endpoint-to-endpoint connectivity relationship. It establishes topology but supplies no conductor, cable or line impedance model | Core `SimpleWireConnection` after creation/commit |
| **Draft Simple Wire** | A Simple Wire relationship held in the Application-owned SLD authoring aggregate before DraftNetwork commit | `DraftConnection(connection_kind=simple_wire)` |

## Lifecycle

### Transmission Line and Power Cable

1. Choose Transmission Line (asset) or Power Cable (asset) from the equipment palette.
2. Place the equipment symbol. The authoring lifecycle stores it as DraftEquipment.
3. Configure engineering data and acquire/validate its endpoint terminals.
4. Commit the draft network. The Application creation contract creates the corresponding Core Line or Cable.
5. The asset participates in network studies using its engineering model.

### Simple Wire

1. Choose Simple Wire (direct connection).
2. Snap to a valid electrical endpoint, then a distinct valid endpoint.
3. If either endpoint belongs to draft equipment, the Application stores the relationship as a DraftConnection in DraftNetwork.
4. If both endpoints are committed Core endpoints, the Application creates a Core SimpleWireConnection through the canonical command/service path.
5. A draft relationship becomes Core connectivity only through the DraftNetwork commit boundary.

The word draft describes authoring lifecycle and ownership, not electrical semantics. A Draft Simple Wire and a committed Simple Wire are the same logical connectivity relationship at different lifecycle stages.

## Invariants

- DraftConnection.connection_kind is simple_wire only. Line and Cable are equipment types and must never be encoded as DraftConnection kinds.
- DraftEquipment.equipment_type identifies Line, Cable, Bus, Breaker, Transformer and other modeled equipment.
- Route points, bends, colors, layers and preview geometry are presentation metadata. They never create electrical connectivity or electrical parameters.
- A Simple Wire has no R/X/B, length, ampacity, thermal or conductor model. Those belong to Line/Cable engineering contracts.
- A Line or Cable asset connects through its own modeled terminals. Do not draw a second Simple Wire over the same modeled branch merely to represent that branch.
- A transient preview is not a DraftConnection until an Application command accepts it.
- Do not call DraftConnection a separate Draft Wire type in APIs or palette labels. Use Draft Simple Wire only when explicitly describing its uncommitted lifecycle state.

## Naming policy

- Palette: Transmission Line (asset), Power Cable (asset), Simple Wire (direct connection).
- Domain/API names remain stable: Line, Cable, SimpleWireConnection, DraftConnection.
- Do not globally rename persisted identifiers, command types, schema fields or tool IDs as a cosmetic cleanup. Any future schema/API migration must be versioned and compatibility-tested.
