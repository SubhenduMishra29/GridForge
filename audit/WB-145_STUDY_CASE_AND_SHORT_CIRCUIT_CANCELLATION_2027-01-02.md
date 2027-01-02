# WB-145 Study Case lifecycle and Short-Circuit cancellation source tranche

Date: 2027-01-02
Working branch: balance/engineering-workbench-continuation-2026-12-25
PR: #2022 (Open / Draft / Unmerged)

## Contribution scan
- Rechecked open PRs and contribution candidates for WB-145 / Studies / Reports / archive / transient / Short-Circuit cancellation. No new open PR was identified as a direct implementation candidate for this tranche.
- Newly active Panel Design/CAD contributions are outside WB-145 and remain for the separate product-scope workstream. No contributor PR was merged or closed.

## Study Case deletion and retained execution history
- Added StudyCaseDeleted as a project/activation-scoped Application event.
- Added StudyService.is_active() for the exact (project, activation generation, Study Case) scope. Application deletion refuses queued/running/cancellation-pending work and refuses foreign or stale Study Case identity.
- Added Application.delete_study_case() and StudyCaseController.delete_study_case(). The operation removes only the runnable Study Case definition; it does not remove live results or archived execution records.
- Added an explicit Delete Selected Case action in the Study Cases authoring surface. Confirmation defaults to No. The action is unavailable outside Study mode, for history-only rows, or for queued/running/cancellation-pending executions.
- StudyProjection refreshes on StudyCaseDeleted. A retained live result with no current definition is labelled history-only; when no live result exists the definition row disappears. Archived records remain in the existing archive surface.

## Study Case project persistence and dirty-state fencing
- ProjectPersistenceService already had Study Case serialization/deserialization and LoadedProject.study_cases. The activation callback already restored StudyCaseDefinition records and rebased activation generation, with rollback preserving the previous in-memory collection. The gap was the project-lifecycle save/dirty-state boundary, not the package serializer itself.
- Added a ProjectLifecycleService Study Case snapshot provider. It captures a sorted immutable tuple at save entry, passes it to the existing ProjectPersistenceService.save(study_cases=...) path, and re-reads the provider after I/O. A concurrent Study Case mutation prevents the persisted baseline from being advanced.
- The provider is configured after Application attaches the lifecycle service. On project activation, the lifecycle records the exact restored Study Case snapshot as the clean baseline; rollback restores the previous baseline.
- Application.is_dirty now includes lifecycle.study_cases_dirty. Study Case create/update/delete events flow through the existing Application event bus and StatusPlugin refresh, so project Save/close/transition gates see Study Case edits.
- No project schema bump or parallel Study Case store was introduced. Existing project.json study_cases serialization and activation restoration remain authoritative.

## Cooperative Short-Circuit cancellation
- Threaded the StudyCancellationToken predicate from the canonical bootstrap Short-Circuit handler through StudyPreparationService, ShortCircuitPreparation, SequenceNetworkPreparation, ShortCircuitAnalysis, ShortCircuitSolver and PhaseDomainShortCircuitSolver.
- Added cancellation checkpoints during topology/model snapshot capture, sequence branch/source preparation, admittance matrix assembly, phase-domain primitive/conductor processing, sequence terminal-current reconstruction and solver stage boundaries.
- A cancellation request raises InterruptedError at a safe boundary. Draft preparation wrappers explicitly preserve InterruptedError rather than converting it to a preparation failure. The bootstrap converts an interruption to the StudyService cancellation result only when the authoritative token is actually cancelled; unrelated InterruptedError still propagates as failure.
- Dense NumPy/LAPACK solve calls are not pre-emptible mid-call; cancellation is checked immediately before and after them. No partial engineering result is published after cancellation.

## Remaining WB-145 source work
- Typed Application/UI package-compatibility readiness projection with explicit project/activation/revision mismatch reasons.
- Managed progress/cancel contracts for synchronous Reports generation/export and remaining Study/archive operations; preserve atomic publication and cancellation semantics.
- Report pagination, print and PDF output, plus stale-source-vs-active-revision warnings.
- Complete archive/comparison provenance and result lifecycle, including exact report lineage after Study Case deletion.
- Remaining Breaker-current/Zone/TCC tolerance evidence integration into report packages and presentation.
- GUI, keyboard-only, screen-reader, save/close/reopen and engineering acceptance remain pending.

## Verification boundary
Source fetch-back and static source inspection only. No tests, imports, compilation, lint/type checks, CI/workflows, startup, runtime, GUI, numerical, keyboard, screen-reader or engineering acceptance checks were run.