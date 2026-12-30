# WB-08 — Project Defaults contract boundary (2026-12-30)

## Baseline
Canonical PR #2022 continuation branch was re-fetched immediately before this batch.
- Canonical head: `8efe5253f13d630d3aea020cfe27d7c045c3a771`
- Madhuri branch: `workbench/default-project-contract-audit-20261230`

## Source evidence
- `core/application/project.py::ProjectContext` contains only immutable `project_id`, `name`, and `path`; it has no project-defaults/configuration field.
- `core/application/project_lifecycle.py::ProjectLifecycleService.new_project` accepts only `name` and optional `project_id`. It creates a new Network and presentation and activates the candidate; no template/default configuration is accepted.
- `core/application/application.py::Application.new_project` likewise accepts `name`, optional `project_id`, and transition decision; it delegates to the lifecycle service.
- `ui/workspace/project_workspace_adapter.py::new_project` forwards project identity/name and presentation setup, not engineering defaults.
- `main.py` New Project action invokes the project dialog and passes only `dialog.project_name` to the workspace adapter.
- `ui/workspace/workspace_preference_store.py` explicitly owns presentation preferences outside project packages, Application revisions and Core engineering data. It cannot be reused as the project/electrical defaults store.
- `core/application/engineering_configuration.py` is an intent-to-update-command preparation boundary for existing equipment, not a project-defaults authority.

## Conclusion
The missing behavior is not merely a menu action or dialog. There is no authoritative typed default/template value crossing the New Project UI → workspace adapter → Application → lifecycle boundary. Enabling Project Defaults or Electrical Defaults now would require inventing a parallel persistence/state owner or silently applying UI-only values.

## Required contract
1. Define a versioned immutable project-template/defaults value in the Application domain, distinct from `ProjectContext` identity/location.
2. Define explicit template scope versus active-project configuration scope. New-project defaults must be snapshotted at creation and must not retroactively mutate existing projects.
3. Extend the New Project transition through UI adapter, Application and lifecycle with a typed defaults argument; validate before activation and preserve rollback semantics.
4. Persist project-scoped engineering configuration through the canonical project package serializer/migrator and expose it through Application read models.
5. Route edits to an existing project's defaults/configuration through Application commands/transactions and revision/undo semantics; do not mutate Core from UI.
6. Separate drawing presentation defaults from electrical model defaults. Drawing defaults may be presentation/document state; electrical conventions must be project-scoped engineering configuration.
7. Preserve explicit units: CT A/A and PT/CVT V/V. Never reinterpret schema-v1 legacy-unqualified evidence or treat it as commissioned.
8. Register the resulting provider/action through the existing `UIActionRouter`; no second command-state authority.

## Disposition
**PROJECT DEFAULTS PROVIDER NOT IMPLEMENTED — CONTRACT GAP CONFIRMED.** No product source was changed. Existing menu items remain disabled with explanatory tooltips. This source-backed audit narrows the next implementation to a deliberate Application/persistence contract design rather than a speculative UI dialog.

## Verification
GitHub source fetch and static call-chain inspection only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, persistence or numerical checks were run.
