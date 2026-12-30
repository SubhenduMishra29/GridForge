# WB-07 — Default menu provider audit (2026-12-30)

## Scope
Native **Default** menu: project defaults, drawing defaults, and electrical defaults. This batch begins the provider-backed completion work without introducing presentation-owned engineering settings.

## Reconciled baseline
- Canonical source: `SubhenduMishra29/GridForge`
- PR #2022 continuation branch: `balance/engineering-workbench-continuation-2026-12-25`
- Freshly fetched head before this batch: `24a59361c718d18aece1ffe17ca91fbbb3080267`
- Madhuri implementation branch: `workbench/default-menu-provider-audit-20261230`

## Findings
- `ui/plugins/menu_plugin.py` defines the three Default submenus: Project Defaults, Drawing Defaults and Electrical Defaults.
- All six leaf entries are deliberately disabled with explicit provider-unavailable explanations.
- The menu leaf action model is routed through `UIActionRouter`; inventing menu callbacks or UI-local settings would violate the existing ownership boundary.
- `ui/plugins/plugin_context.py` exposes a generic `settings` collaborator, but the source search did not establish a typed Application-owned engineering-defaults contract, persistence owner, revision behavior, or command/read-model lifecycle.
- No `ProjectDefaults` / `ElectricalDefaults` service or corresponding authoritative typed settings contract was found in the inspected source search. Workspace preferences are explicitly presentation state and are not an acceptable store for engineering defaults.

## Disposition
No fake handlers, local mutable settings, QSettings-backed engineering defaults, or duplicate action state were added. The existing disabled entries remain fail-closed and explain why they are unavailable.

## Required implementation contract before enabling these entries
1. Application-owned, typed defaults model with explicit scope (application template defaults vs project defaults).
2. Explicit schema/version and validation for naming/numbering, drawing sheet/annotation, and electrical system conventions.
3. Engineering-unit defaults must preserve CT A/A and PT/CVT V/V basis; no silent reinterpretation of legacy unqualified evidence.
4. A command/transaction path for project-scoped changes, with revision/undo semantics where project data is affected.
5. A read-only Application projection and provider registration into the existing action composition/router.
6. Clear separation between template defaults used during new-project creation and defaults that may alter an existing project.
7. UI dialog editors must stage changes and Apply/Discard/Cancel through the Application-owned contract; no direct Core mutation.

## Status
**AUDIT COMPLETE — IMPLEMENTATION BLOCKED BY MISSING AUTHORITATIVE PROVIDER CONTRACT.** The Default menu hierarchy and disabled explanations already exist. No product-code behavior was changed in this batch because no safe owner/contract was established.

## Verification
Source fetch and static search only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, persistence or numerical checks were run.
