# SH-11 — FBD Core, Application and Editor Foundation

Date: 2026-12-25
Status: PARTIAL — CORE CONTRACTS, TRANSACTIONAL COMMANDS, APPLICATION READ MODELS AND INITIAL FBD AUTHORING SURFACE IMPLEMENTED; EXECUTION/LIFECYCLE ACCEPTANCE OPEN
Branch: `sh11/fbd-core-contracts`

## Scope implemented

### Core model and persistence
- Added `core/control/fbd.py` with headless immutable contracts for typed FBD variables, function-block instances, directed signal connections, pages and project/program documents.
- Added identity, finite-coordinate, uniqueness, serialization and declared-variable-reference validation.
- Added page/local variable owner identities while preserving FBDVariable positional constructor compatibility. Page-scoped variables must belong to an existing page; local variables must belong to an existing function-block instance. Name uniqueness is evaluated within the owning scope.
- Enforced document-wide node identity, owner-scope restrictions on variable bindings and typed initial values for Boolean, integer, real, string and temporal families. Integer initial values are bounded to their IEC widths; REAL/LREAL values must be finite and REAL is bounded to single precision.
- Added direction-separated input/output port snapshots to FBD nodes, with a definition version.
- Added IEC 61131-3 type normalization and validation for variables, ports and connections.
- FBD page validation enforces same-page node references, known source output and target input ports, exact source/target/connection type compatibility, one driver per input and no simultaneous wire/variable driver on an input.
- FBD document validation checks input/output variable bindings against the corresponding port direction and data type.
- Exported the FBD contracts through `core.control`.
- Added optional FBD persistence to the existing project-owned `ControlConfiguration`, preserving positional constructor compatibility and legacy configurations without an FBD payload.

### Application commands and read models
- Exposed the FBD document through the canonical `ControlProgramReadModel`.
- Added `control.set_fbd_document` / `SetFBDDocument`, routed through the existing Control handlers and bootstrap-registered CommandManager.
- Added dedicated commands and handlers for page add/remove, node upsert/remove, typed-port connect/disconnect, and variable upsert/remove.
- Each fine-grained operation builds and validates an immutable candidate aggregate before assignment, then records one prior-document snapshot in the existing Transaction. Node deletion removes incident connections and its local variables atomically; page deletion removes its page-scoped and owned local variables. Variable deletion rejects live references.
- Added Application function-block definition read models via `ControlApplicationService.describe_function_block` and `Application.describe_control_function_block`. Port contracts are projected from existing Core Control component `input_definition()` and `output_definition()`; no parallel component registry or execution engine was introduced.
- Added detached Application read models for FBD document, page, node, connection and variable state. The ControlProgramReadModel now exposes this projection alongside the Core document.
- Application read models compare persisted node definition version and port snapshots with the canonical current definition and classify each node CURRENT, UPDATE_AVAILABLE or UNAVAILABLE. The canvas marks stale snapshots; explicit node update refreshes them through Application commands, with Core rejecting invalidated connections/bindings.
- FBD document schema version is pinned to 1; unsupported versions fail closed.
- Exposed the canonical Control component capability list through Application for FBD authoring.
- Corrected TON/TOF/TP timer alias handling while resolving definition contracts.

### FBD editor and Variables pane
- Added a dedicated Function Block Diagram tab beside Ladder in the existing ControlWorkspace.
- Both views refresh from the same ControlProgramReadModel through the existing ControlUpdateCoordinator.
- Added a passive FBD canvas projection showing function-block instances, typed input/output ports and directed connections.
- Added a Variables pane showing variable name, IEC data type, scope/owner, initial value and retain/constant flags.
- Added Application-command-driven page creation/removal, function-block instance creation/removal/update, typed port connection/disconnection and variable creation/removal.
- Existing nodes can be renamed, repositioned and reconfigured through node upsert. Port snapshots are re-resolved from Application/Core definitions; invalidated port connections or bindings are rejected by aggregate validation.
- Function-block types and port definitions are resolved from Application/Core capability APIs. Configuration is supplied as JSON and node snapshots retain port definitions and definition version.
- Variables pane supports global/program/page/local scope creation with explicit page/instance ownership and input/output variable binding/unbinding. Variable choices are filtered by scope visibility and exact type.
- FBD node parameters and variable metadata are recursively detached/frozen; unsupported objects, cycles, non-string mapping keys and non-finite floats are rejected. Serialization recursively thaws immutable nested structures.
- UI changes execute through `Application.execute()`; no UI-owned engineering authority, second command registry or second undo system was introduced.

## FBD runtime integration

- Compiles FBD nodes into the existing `LadderProgram.engine` / canonical `LogicEngine`; no second execution engine is created. Runtime component identities are deterministic from document and node IDs.
- Compiles page connections to LogicEngine signal edges and variable output-to-input bindings to generated signal edges, including cross-page global/program variables. The Core document rejects multiple output drivers.
- Un-driven input variables resolve from initial values or caller-supplied values under the exported `FBD_EXTERNAL_VARIABLE_INPUTS_KEY` in `ControlExecutionContext.external_inputs`. Output-bound variable values are returned in `ControlEvaluationResult.metadata["fbd_variable_outputs"]`.
- The compiler validates saved function-block version and exact input/output port snapshots against canonical component definitions. Stale/unavailable definitions, graph compilation failures and bound RETAIN variables disable the FBD runtime and expose diagnostics through the Control read model and FBD workspace, without preventing authoring. Ladder execution remains available unless a physical action binding references a disabled FBD node.
- Constant variables cannot be output-driven or externally overridden. RETAIN-bound variables persist as authored data but disable FBD runtime execution until retained-value persistence is implemented. Unchanged FBD component state is preserved across in-session document edits.
- Runtime FBD components and generated connections are excluded from Ladder persistence/read projections. The FBD document remains the persisted source; runtime state is not yet persisted across project reopen.

## Project-package persistence integration

- Confirmed the canonical `.gridforge` save path writes `ControlConfiguration.to_dict()` under the project `control` payload; the FBD document is therefore persisted with the project-owned Control aggregate.
- The load path reconstructs `ControlConfiguration.from_dict()`, which restores the versioned FBD document and validates project/program identity. The optional FBD field preserves compatibility with older Control payloads that do not contain it.
- During project activation, the existing bootstrap configures `ControlEngine` from the loaded Control configuration; this compiles the FBD document into the canonical LogicEngine. The Control service activation also synchronizes the same runtime projection.
- Generated FBD runtime components and connections are not serialized as Ladder components/connections. The FBD document remains their source of truth.

**Source:** `core/persistence/project_persistence.py`; `core/control/configuration.py`; `core/application/bootstrap.py`; `core/control/engine.py`.

**Not yet accepted:** no save/reopen round-trip tests or runtime/GUI checks were run. Function-block runtime state and RETAIN variable values are not persisted across project reopen.

## Architecture boundary

- FBD is a distinct authoring representation; it does not reuse Ladder rung membership.
- Core contracts contain no Qt, graphics-scene, UI or plugin imports.
- Function-block port contracts originate from canonical Core Control component definitions.
- Coordinates are persisted presentation metadata; execution semantics remain outside the FBD UI and must be reconciled with the canonical Control execution model.
- All persistent FBD changes use the existing Application CommandManager and Transaction history authority.
- The FBD canvas is a projection; it does not evaluate logic or execute Control cycles.

## Still open

1. Add explicit schema/definition migration for future persisted FBD document and function-block definition versions; current stale snapshots are detected and require explicit refresh.
2. Complete project archive/save/reopen compatibility and provenance lifecycle handling for FBD documents, including retained-value snapshots.
3. Define and implement persistence for function-block instance memory beyond the currently persisted RETAIN-bound variable values; timers and arbitrary component internals are not serialized.
4. Add revision/conflict semantics for concurrent editor sessions.
5. Complete authorized tests and runtime/GUI engineer-journey acceptance.

Expression-level variable visibility/resolution, stable scoped identifier lookup, typed expression compilation, dependency ordering and cycle diagnostics are present in the current source. Expression evaluation remains a bounded pre-scan stage on the canonical LogicEngine path; it does not introduce a second execution engine. On 2026-12-27, the parser was corrected to reject STRING and temporal identifiers at compile time because the supported expression grammar/evaluator accepts only BOOL and numeric IEC types. This closes a source-level mismatch that previously deferred the rejection until runtime value validation.

RETAIN-bound FBD variable values are now persisted separately in the optional project control_runtime_state member and restored only after candidate Control runtime configuration. The persisted snapshot is contract-fenced by project/document/configuration identity. This does not persist arbitrary function-block instance memory or establish save/close/reopen acceptance.

## Verification boundary

Source fetch-back and source inspection only. No tests, imports, compilation, CI, workflows, startup, runtime, GUI or numerical checks were run. This is not an SH-11 or FBD implementation closeout.
