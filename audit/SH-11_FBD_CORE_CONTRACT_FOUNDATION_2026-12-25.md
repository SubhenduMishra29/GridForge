# SH-11 — FBD Core Contract Foundation

Date: 2026-12-25
Status: PARTIAL — CORE CONTRACTS, PERSISTENCE, APPLICATION AGGREGATE COMMAND AND TYPED PORT VALIDATION IMPLEMENTED; EDITOR/RUNTIME INTEGRATION OPEN
Branch: `sh11/fbd-core-contracts`

## Scope implemented

- Added `core/control/fbd.py` with headless immutable contracts for typed FBD variables, function-block instances, directed signal connections, pages and project/program documents.
- Added identity, finite-coordinate, uniqueness, serialization and declared-variable-reference validation.
- Added page/local variable owner identities while preserving FBDVariable positional constructor compatibility. Page-scoped variables must belong to an existing page; local variables must belong to an existing function-block instance. Name uniqueness is evaluated within the owning scope.
- Enforced document-wide node identity, owner-scope restrictions on variable bindings and typed initial values for Boolean, integer, real and string families.
- Added direction-separated input/output port snapshots to FBD nodes, with a definition version.
- Added IEC 61131-3 type normalization and validation for variables, ports and connections.
- FBD page validation enforces same-page node references, known source output and target input ports, exact source/target/connection type compatibility, one driver per input and no simultaneous wire/variable driver on an input.
- FBD document validation checks input/output variable bindings against the corresponding port direction and data type.
- Exported the FBD contracts through `core.control`.
- Added optional FBD persistence to the existing project-owned `ControlConfiguration`, preserving positional constructor compatibility and legacy configurations without an FBD payload.
- Exposed the FBD document through the canonical `ControlProgramReadModel`.
- Added `control.set_fbd_document` / `SetFBDDocument`, routed through the existing Control handlers and bootstrap-registered CommandManager.
- Added Application-owned aggregate replacement with deserialization, active-program identity and aggregate validation, local failure recovery and transaction-recorded undo. The canonical Control event path publishes `ControlProgramChanged`.
- Added dedicated commands and handlers for page add/remove, node upsert/remove, typed-port connect/disconnect, and variable upsert/remove.
- Each fine-grained operation builds and validates an immutable candidate aggregate before assignment, then records one prior-document snapshot in the existing Transaction. Node deletion removes incident connections and its local variables atomically; page deletion removes its page-scoped and owned local variables. Variable deletion rejects live references.
- Added Application function-block definition read models via `ControlApplicationService.describe_function_block` and `Application.describe_control_function_block`. Port contracts are projected from the existing Core Control component `input_definition()` and `output_definition()`; no parallel component registry or execution engine was introduced.
- Corrected TON/TOF/TP timer alias handling while resolving definition contracts.

## Architecture boundary

- FBD is a distinct authoring representation; it does not reuse Ladder rung membership.
- The contracts contain no Qt, graphics-scene, UI or plugin imports.
- Function-block port contracts originate from canonical Core Control component definitions.
- Coordinates are persisted presentation metadata; execution semantics remain outside the FBD UI and must be reconciled with the canonical Control execution model.
- Aggregate replacement uses the existing Application CommandManager and Transaction history authority. No second execution or undo engine was introduced.

## Still open

1. Connect the FBD editor to `Application.describe_control_function_block` and persist canonical definition snapshots with version migration handling.
2. Implement FBD page/node/connection/variable read-model projections and the FBD editor/variables pane.
3. Define and implement FBD-to-runtime compilation/binding through the existing Control execution authority.
4. Complete archive/save/reopen compatibility and migration handling across project lifecycle and study provenance.
5. Add strict recursive JSON validation for parameters and metadata, plus expression-level variable visibility/resolution rules.
6. Add fine-grained command conflict/revision semantics for concurrent editor sessions.
7. Perform tests and runtime/GUI acceptance only when explicitly authorized.

## Verification boundary

Source fetch-back and source inspection only. No tests, imports, compilation, CI, workflows, startup, runtime, GUI or numerical checks were run. This is not an FBD implementation closeout.
