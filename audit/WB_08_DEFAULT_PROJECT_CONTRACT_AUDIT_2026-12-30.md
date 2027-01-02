# WB-08 — Project Defaults contract boundary (2026-12-30)

## Source evidence
- ProjectContext contains only immutable project_id, name and path.
- ProjectLifecycleService.new_project and Application.new_project accept no typed defaults contract.
- ProjectWorkspaceAdapter.new_project and the New Project action forward project identity/name and presentation setup, not engineering defaults.
- WorkspacePreferences are presentation state outside project packages, Application revisions and Core engineering data.
- EngineeringConfiguration prepares updates to existing equipment; it is not a project-defaults authority.

## Required contract
1. Define a versioned immutable project-template/defaults value in Application, distinct from ProjectContext identity/location.
2. Separate template scope from active-project configuration; snapshot new-project defaults at creation.
3. Extend New Project UI → adapter → Application → lifecycle with typed defaults, validation before activation and rollback semantics.
4. Persist project-scoped engineering configuration through the canonical project package serializer/migrator and expose it through Application read models.
5. Route existing-project edits through Application commands/transactions and revision/undo semantics.
6. Separate drawing presentation defaults from electrical model defaults.
7. Preserve CT A/A and PT/CVT V/V; never recommission legacy unqualified evidence implicitly.
8. Register actions through UIActionRouter, without a second state authority.

## Disposition
Project Defaults provider is not implemented. Existing menu entries remain disabled; no product source changed.

## Verification
Static call-chain inspection only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, persistence or numerical checks were run.
