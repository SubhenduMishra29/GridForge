# SH-11 — FBD Core Contract Foundation

Date: 2026-12-25
Status: PARTIAL — CORE CONTRACTS ADDED; APPLICATION/PERSISTENCE INTEGRATION OPEN
Branch: `sh11/fbd-core-contracts`

## Scope implemented

- Added `core/control/fbd.py` with headless, immutable contracts for:
  - typed FBD variables and scope;
  - function-block instances, parameters and variable bindings;
  - typed directed signal connections;
  - independently ordered FBD pages;
  - project/program FBD documents and canonical variable registry.
- Added identity, finite-coordinate, uniqueness, same-page connection-reference and declared-variable-reference validation.
- Added dictionary serialization/deserialization methods to the FBD contracts.
- Exported the contracts through `core.control`.

## Architecture boundary

- FBD is a distinct authoring representation; it does not reuse Ladder rung membership.
- The contracts contain no Qt, graphics-scene, UI or plugin imports.
- Coordinates are persisted presentation metadata; execution semantics remain outside the FBD UI and must be reconciled with the canonical Control execution model.
- This change does not introduce a second execution engine.

## Still open

1. Integrate FBDDocument into the project-owned ControlConfiguration serialization lifecycle.
2. Add Application commands, handlers, transactional undo/redo and read models for document/page/node/connection/variable changes.
3. Add function-block definition/port contracts and enforce source/target port direction and data-type compatibility against those definitions.
4. Add FBD editor and variables pane as UI projections of Application read models.
5. Define and implement FBD-to-runtime compilation/binding through the existing Control execution authority.
6. Add archive/save/reopen compatibility and migration handling.
7. Perform tests and runtime/GUI acceptance only when explicitly authorized.

## Verification boundary

Source fetch-back and source inspection only. No tests, imports, compilation, CI, workflows, startup, runtime, GUI or numerical checks were run. This is not an FBD implementation closeout.
