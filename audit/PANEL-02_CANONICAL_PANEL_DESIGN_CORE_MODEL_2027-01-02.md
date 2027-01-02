# PANEL-02 — Canonical physical Panel Design Core model

Date: 2027-01-02

## Baseline and preservation

- Authoritative continuation: PR #2022, branch `balance/engineering-workbench-continuation-2026-12-25`.
- Re-fetched #2022 head at start of this tranche: `3630dc186745e56f343051a8ea267d4282992a06`.
- Madhuri implementation branch: `panel/panel-design-aggregate-20270102`, created from that exact head.
- PANEL-01 (#2280), DWG contributions #2275–#2284 and other agent work were left untouched. No root-main commit or merge.

## Implemented

- Added immutable Core records in `core/model/panel_design.py`: `PanelDimensions`, `PanelEquipmentReference`, `PanelPlacement` and `PanelDesign`.
- Physical enclosure dimensions and placement dimensions are explicitly millimetres; placement rotation is degrees in the panel-local plane.
- Equipment placements require both canonical Core equipment ID and exact equipment-incarnation ID. They do not construct or duplicate Core equipment.
- Accessories use a separate accessory identity and cannot masquerade as electrical equipment.
- Fail-closed value validation covers non-empty identities, finite/positive dimensions, finite coordinates/rotation, unique placement IDs, unique equipment incarnations per panel and unique accessory identities.
- Rejects negative placement origins and placements extending beyond declared enclosure width/height.
- Exported the model through `core.model`.

## Authority boundary

Core owns the validated physical arrangement and stable references to existing electrical objects. Application must own project activation fencing, immutable commands, transactions, revision progression, events, persistence/migrations and read models. UI remains presentation-only. Drawing-space coordinates and SLD/DWG symbols are not physical placement authority. Blender remains a downstream consumer of an Application-derived, revision-bound snapshot.

## Not yet implemented

- Application commands/handlers and transactional create/update/retire lifecycle.
- Project package serialization, backward-compatible migration and save/reopen.
- Application read model and host composition with the existing PANEL-01 Blender interchange contract.
- Compartment/section and mounting-interface catalogues, explicit approved geometry assets, clearances/collision rules and engineering approval workflow.
- Panel Design workspace, GA/front-elevation drawing generation and Drawing Register integration.

## Verification

Source fetch-back and branch comparison only. No tests, imports, compilation, lint/type checks, CI/workflows, startup, runtime, GUI, Blender, geometry, persistence or engineering acceptance checks were run.

## PANEL-03 — Application lifecycle foundation

- Added `core/application/commands/panel_design_commands.py` with reversible `SetPanelDesignCollectionCommand`.
- Added `core/application/services/panel_design_service.py` with active-project Network/generation fencing, immutable expected-snapshot checks, exact equipment-incarnation validation through an injected resolver, transaction undo registration, create/revise/retire preparation and lifecycle transition guards.
- Exported the command and service through the public Application command/service packages.
- Retired Panel Designs cannot be revised or reactivated; designs cannot be physically removed from the project collection.
- **Not yet connected:** ProjectLifecycleService activation/open/close/replace hooks, project-package persistence/migrations, Application read model, and PANEL-01 Blender host composition.
- **Verification:** source fetch-back and branch comparison only. No tests, imports, compilation, lint/type checks, CI, runtime, GUI, Blender or engineering acceptance checks.
