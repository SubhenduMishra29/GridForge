# Control Component Instance Identity Contract

**Status:** Proposed V2 Control contract; source-audited, not implemented or accepted  
**Scope:** Control component lifetime identity, stale-reference rejection, undo/redo and project persistence  
**Owner boundary:** Core owns component identity; Application owns identity allocation at command creation, lifecycle and transaction semantics; UI consumes identity through Application read models.

## 1. Problem and source baseline

The current Control configuration serializer is schema version 1. Each persisted component contains `component_id`, `component_type`, `order` and `configuration`. Rung elements, signal connections, explicit dependencies and action bindings refer to components by `component_id`. `LogicComponentRecord` contains the component object and execution order but no distinct lifetime identity. The Control read model and component lifecycle commands likewise expose or address components by `component_id`.

Removal unregisters the component and graph references. A later registration may reuse the same `component_id`. The existing UI stale-connection preflight re-reads the current Application model and compares port names/types, but cannot distinguish an old component snapshot from a newly created component with the same ID and identical port contract.

The project package currently has its own schema version (11); Control has an independent nested schema version (1). Do not change the project-package version merely to evolve the Control sub-schema.

## 2. Identity model

Keep two distinct identifiers:

- **`component_id` — semantic locator:** human/workflow-facing identifier unique within the active Control program. It remains the lookup key used by existing ladder and connection APIs during the compatibility transition.
- **`component_instance_id` — immutable incarnation identity:** opaque UUID identifying one specific lifetime of one registered Control component. It is not a display name, type, rung position, component ID, configuration revision or runtime state.

Rules:

1. Every newly created component incarnation receives a fresh UUID before its immutable Add Control Component command is constructed. The UUID is part of that command payload, so re-executing the same command during redo preserves the same identity.
2. Removing a component ends that incarnation. Adding a new component later with the same `component_id` must allocate a different `component_instance_id`.
3. Undoing a removal restores the exact prior component incarnation and UUID. Redoing that removal removes that same incarnation. Undoing an add removes the identity created by that add command; redoing the same add restores it.
4. In-place reconfiguration (`UpdateControlComponent`) preserves `component_instance_id`; a replacement object created to represent the same semantic component is not a new incarnation.
5. IDs are never recycled for a different incarnation, including across save/reopen, project copy, or branch/revision operations. Project copy semantics must be explicit: a copied project retains engineering object identity only if it is a revision/continuation of the same project; an independent fork/clone must remap project-scoped identities consistently. This copy policy requires an Application-level decision before implementation.
6. UUIDs are generated at the Application command boundary, not by UI widgets, renderers, Core constructors with hidden randomness, or a second identity registry.

## 3. Ownership and API propagation

- Core `LogicComponentRecord` (or the canonical Core component identity value it owns) carries `component_instance_id`. Core remains the authority for the currently registered incarnation.
- Application read models expose both `component_id` and `component_instance_id`.
- Add, remove, update, connect and disconnect commands carry expected instance identity for every component endpoint they mutate or reference. Application validates the expected UUID against the currently registered record before mutation; missing/mismatched UUID is a stale-command rejection, not a fallback to `component_id` alone.
- The same precondition applies to delayed UI gestures and selection actions. A stale selection or port snapshot must fail closed even if a replacement happens to have the same ID, port name and type.
- Application events include `component_instance_id` alongside `component_id`; projections and caches key component lifetime state by instance identity.
- Core remains non-Qt. UI must not create, own or mutate the identity.

## 4. Control schema version 2

Increment only the nested Control configuration schema from 1 to 2 when implementation is approved.

For each component persist `component_instance_id` alongside the existing component fields. Every Control-owned persisted reference must be tied to the same incarnation, not merely to a reusable string ID:

- Ladder rung element references.
- Signal connection source and target endpoints.
- Explicit execution dependency source and target.
- Control action binding source component.
- Any other Control-owned association that points to a component.

On load, validate that each reference's `component_id` resolves to exactly one component and its `component_instance_id` matches that component. Reject duplicate instance UUIDs, missing identities, dangling references, and mismatched endpoint identities. Do not silently repair a v2 mismatch by resolving on `component_id` alone.

### Legacy schema v1 migration

Schema v1 contains no historical incarnation token. Migration cannot reconstruct a past remove/re-add history that was never persisted. For each v1 component, derive one deterministic UUIDv5 from a fixed, documented GridForge namespace and the tuple `project_id / program_id / component_id`. Use that same migrated UUID for all references to the component. Repeated loads of the same v1 package therefore produce the same identity. The next save writes schema v2 and persists the identity.

The deterministic migration identity represents the one incarnation visible in the legacy snapshot; it makes no claim about unrecorded earlier incarnations. Reject unsupported future Control schema versions. Keep v1 reading until the project's supported migration policy explicitly retires it.

## 5. Connection and topology semantics

- Connections remain Core-owned graph relationships. The transitional serialized endpoint includes both the legacy `component_id` and the endpoint `component_instance_id`.
- A component removal removes all live connections/dependencies that reference that incarnation as it does today.
- A later component with the same `component_id` does not inherit old connections, action bindings, rung references, or selection state.
- A connection command must provide both endpoint incarnation IDs. Core validates that both endpoints still refer to those active incarnations before validating port existence, type compatibility, occupancy and cycle constraints.
- The UUID supplements rather than replaces typed-port and graph validation; Core remains final topology authority.

## 6. Transaction, undo and redo semantics

Identity allocation occurs once when the immutable add command is created, not on each execution. The command's UUID is stable through command history. Undo/redo must restore/remove the exact incarnation, its prior state, rung placement/order and graph relationships through the existing Application transaction journal. Failed operations must leave both topology and identity unchanged. A failed or rolled-back add must not publish a committed creation event.

## 7. Migration and acceptance requirements

Implementation must be a coordinated Core + Application + persistence + UI/read-model change, not a local UI patch. Before acceptance, author regression coverage for:

1. New add receives a fresh instance UUID; same command redo reuses it.
2. Remove then add with the same `component_id` receives a different UUID.
3. Undo remove restores the exact original UUID, state, rung placement and graph; redo removes that same UUID.
4. Compatible in-place update preserves UUID; incompatible update rolls back without identity/topology drift.
5. Old port/selection/command snapshots are rejected after same-ID replacement, even when port names/types match.
6. Connection and explicit dependency endpoints round-trip with matching identities; mismatches and dangling UUIDs fail closed.
7. Schema v1 migration is deterministic across repeated loads and produces valid schema v2 on save.
8. Schema v2 save/reopen preserves all component and reference UUIDs exactly.
9. Duplicate UUIDs, malformed UUIDs, wrong-project migration scope and unsupported schema versions are rejected.
10. Project clone/fork behavior is explicitly decided and tested before IDs are remapped or retained.

Tests must be run in the authorized acceptance phase; authored-only source is not acceptance.

## 8. Explicit non-goals and open decisions

- Do not replace `component_id` across the entire Control API in one change.
- Do not introduce a global identity registry or UI-owned port registry.
- Do not reuse SLD equipment IDs, Control action IDs or project activation generations as component incarnation IDs.
- Do not silently change project-copy semantics.
- Do not implement UUID fields in isolation before the command, read-model, event, undo/redo and persistence contracts are aligned.

**Decision gate:** This document proposes the narrow V2 contract. It does not claim implementation, migration, save/reopen correctness, or engineering acceptance. Obtain architecture-owner approval before the coordinated implementation tranche.
