# SH-12 — Project lifecycle callback ownership contract

**Baseline:** canonical Engineering Workbench PR #1696, base commit `1f9f1f922e08bb10728c3a147a92701a2138a0d3`  
**Implementation stream:** Madhuri fork  
**Work item:** GF-MASTER-0155

## Ownership model

- `ProjectLifecycleService` keeps its constructor/base project-state and presentation activators separate from owner-scoped registrations.
- Project-state callbacks are retained as ordered owner registrations. Presentation and post-network activators are keyed by owner, so a subsequent registration by the same owner replaces that owner's slot rather than overwriting the base or another owner's slot.
- Each effective callback chain is rebuilt from newest owner registration to older owner registrations and finally the base callback, preserving the prior composition semantics.
- Compensation is executed in reverse activation order. If activation fails, already-created compensation callbacks are attempted in reverse order; multiple compensation failures are retained in a `BaseExceptionGroup`.
- `detach_application_callbacks(owner)` removes only entries whose owner is the exact same object. It does not clear base callbacks or callbacks belonging to other owners.

## Application lifecycle

- `Application` creates one opaque lifecycle callback owner token.
- `attach_project_lifecycle()` registers its project-state callbacks and SLD presentation/post-network callbacks under that token.
- Later Application presentation configuration updates only the presentation callback slot owned by that token.
- `Application.shutdown()` detaches the token before releasing the other cross-service callbacks and executor resources.
- Shutdown is serialized and idempotent. Command execution, project transitions, study submission, Control scheduling, lifecycle reconfiguration and other mutating entry points reject new work after disposal.
- Presentation configuration snapshots capture and restore the unowned base activator, then rebuild the owner chain; they do not capture a composed chain containing Application closures.

## Regression coverage deferred

- Detaching one owner preserves base callbacks and a second owner in all three callback families.
- Callback execution order and reverse compensation order are recorded.
- Repeated detach is a no-op.
- Application shutdown detaches its lifecycle callbacks while preserving a replacement owner's callback.
- Repeated shutdown is safe and command execution after shutdown is rejected.

Contributor regression-test sources were reviewed but not copied into this source-only tranche; test authoring and execution are deferred. No imports, compilation, lint, CI/workflows, startup, runtime, GUI or numerical checks were run.

## Acceptance boundary

This is source-level correction only. SH-12 remains PARTIAL pending authorized test execution and full project-transition acceptance with multiple callback owners, including replacement-owner registration before and after Application attachment and failures during activation/compensation.


## Follow-up correction — strict owner identity

- Presentation and post-network callback slots are stored as owner/callback entries and replaced or detached using `is`, not dictionary key equality.
- Distinct owner objects that compare equal therefore cannot overwrite one another or be detached accidentally.
- Application marks its callback ownership before the first owner registration, allowing shutdown to detach a partially attached composition after a later registration failure.
- Source-only correction; no tests or runtime checks were executed.
