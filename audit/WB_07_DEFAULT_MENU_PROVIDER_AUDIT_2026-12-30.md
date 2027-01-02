# WB-07 — Default menu provider audit (2026-12-30)

## Findings
- The native Default menu contains Project Defaults, Drawing Defaults and Electrical Defaults; all six leaf actions are disabled with provider-unavailable explanations.
- Leaf action state and dispatch remain owned by UIActionRouter.
- PluginContext.settings is a generic collaborator, not evidence of a typed Application-owned engineering-defaults contract, persistence owner or revision lifecycle.
- WorkspacePreferences are presentation-only and cannot store engineering defaults.
- No ProjectDefaults/ElectricalDefaults service or authoritative typed settings contract was established.

## Required implementation contract
1. Application-owned typed defaults model with explicit application-template versus active-project scope.
2. Versioned schema and validation for naming/numbering, drawing sheet/annotation and electrical conventions.
3. Preserve CT A/A and PT/CVT V/V; never silently reinterpret legacy unqualified evidence.
4. Project-scoped changes use Application commands/transactions and revision/undo semantics where project data is affected.
5. Read-only Application projection and UIActionRouter provider registration.
6. Separate new-project template defaults from edits to an existing project.
7. Editors stage changes and Apply/Discard/Cancel through Application-owned contracts; no direct Core mutation.

## Disposition
Audit complete; implementation blocked by the missing authoritative provider contract. Keep existing entries disabled. No fake handlers, UI-local settings or duplicate action state.

## Verification
Source fetch and static search only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, persistence or numerical checks were run.
