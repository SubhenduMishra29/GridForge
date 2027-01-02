# WB-11 — Library menu provider and authority audit

Date: 2026-12-30
Canonical PR #2022 baseline: `41d5c3b255254bbfee3f41d36b86c74991b1e160`.

## Existing Library surface

The native Library menu's `view.libraries_workspace` action is registered and routes to the canonical Libraries workspace. The workspace is not an empty placeholder. Source inspection of `ui/editors/library/library_workspace_view.py` confirms these existing read/interaction surfaces:

- Equipment Library: reads the canonical `EquipmentRegistry.catalogue()`, supports search, shows equipment type/name/category/terminal roles/placement tool and definition details, and activates selected equipment through the existing ToolManager SLD placement workflow.
- Model Library: exposes canonical creation/model parameter schemas as read-only definitions; model creation is routed through the existing Application workflow, while existing project instances are inspected through the canonical project read model/Inspector.
- Simulation Providers: displays registered solver provider descriptors from the Application-owned registry as a separate read-only catalogue. It does not treat solver plugins as equipment model definitions or instantiate solvers.
- Project Equipment: displays project-scoped Application read-model inventory and directs engineering edits to the canonical Properties Inspector / Application command path. Inventory refresh is fenced by project identity and activation generation.
- Drawing Register: reads project-scoped issued drawing records from the Application read model, checks project identity and activation generation, and offers source-document navigation and Drawing Manager access where available.

## Menu gap and disposition

The Library menu currently exposes Engineering Libraries as an active workspace action. Package import/management and Equipment Catalogue Management remain disabled with explicit provider-unavailable explanations.

The inspected Library workspace provides catalogue consumption, search, read-only schema/provider views, project inventory, and governed drawing-register access. It does not establish a package import/export/version/dependency/signature lifecycle, nor an authorized mutation service for shared equipment definitions. The UI's read-only catalogue is not a package manager and must not be upgraded to mutate shared definitions directly. Project equipment changes must remain separate from shared definition maintenance.

## Required contracts before enabling disabled actions

1. Package lifecycle: versioned manifest and content identity; schema compatibility/migration; dependency resolution; trusted provenance/signature policy; staged validation; atomic install/update/rollback; project/package reference and removal semantics.
2. Catalogue administration: Application-owned authorized commands/services for add/update/deprecate/remove, immutable definition identity/versioning, compatibility checks against existing project instances and saved documents, and transactional persistence.
3. Read-model refresh and cache invalidation across active projects/workspaces without cross-project leakage.
4. Explicit distinction between built-in equipment definitions, external package definitions, solver provider descriptors, and project equipment instances.
5. Register menu actions only after these owning providers exist; route all actions through UIActionRouter and retain current workspace/ToolManager/Application ownership.

## Conclusion

No product-code change is justified in this audit batch: the active Engineering Libraries action already reaches the implemented workspace, and enabling either disabled management entry would imply capabilities not established by the inspected contracts. Preserve the disabled reasons; do not add fake handlers, UI-local mutation or package state.

## Verification boundary

Static source inspection only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, package installation, persistence round-trip, signature verification or engineering acceptance checks were run.
