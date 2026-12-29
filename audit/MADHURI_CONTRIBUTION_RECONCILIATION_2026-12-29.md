# Madhuri Contribution Reconciliation — 2026-12-29

## Scope and integration target

Repository: `SubhenduMishra29/GridForge`  
Target branch: `balance/engineering-workbench-continuation-2026-12-25`  
Observed branch HEAD before this reconciliation: `76ef58c9c1b6fa32867e077da448ab93ae77c789`.

This is a source-level reconciliation of the inspected Madhuri contribution set. It is not a blanket merge of the Madhuri fork or a claim that every historical PR has been fully audited. Closed status is not treated as proof of integration. No PR was merged or closed as part of this work.

## Verified contribution dispositions

### PR #2089 — PRO-04 Protection Zone authoring

- PR state: closed, unmerged draft; branch was based on canonical #2022 head `6c4744fd6dca53c063c8ac3bddad474d69ab0821`.
- The contribution's `ui/protection/protection_zone_panel.py` exists on the target branch as a later revision (fork blob `c53128f91e876ece43f5f1a3e072a8d258d67eed`; target blob `a09b0c296658c56802b8d00eb6c9c14a9c031b6b`). The target revision adds explicit `dispose()` cleanup, clears project-scoped state and releases the Application reference.
- `ui/protection/protection_workspace.py` on the target imports and constructs `ProtectionZonePanel`; the target workspace is newer than the PR branch and uses the shared `EngineeringCanvasView` path.
- Disposition: feature source is present and advanced on target; do not cherry-pick the older panel/workspace.

### PR #2066 — FBD lexical resolution and typed expression primitives

- PR state: closed, unmerged draft; source branch was based on canonical #2022 head `437ef2b773ea8c48d3799fb2d4de31e4a73035e9`.
- `core/control/fbd_expression.py` exists on target as a later implementation (fork blob `5360075a3efcf3a292ad855bdafbdc8af6cc4242`; target blob `fa898026adc025a8b0f13f20e970ba423c570e93`). Target adds explicit expression length/token/depth/evaluation bounds, integer range constraints and `FBDExpressionBinding` integration.
- `core/control/fbd.py` is also more advanced on target: schema v2 and persisted expression-binding model are present beyond the PR's schema-v1 expression primitives.
- Disposition: retain target implementation; do not cherry-pick older parser or FBD model files. Expression execution integration and broader IEC semantics remain distinct follow-up work, not inferred complete by this reconciliation.

### PR #2041 — SLD-18 atomic local-earth lifecycle

- PR state: closed, unmerged draft; source branch was based on canonical #2022 head `2d40e8adba5748369889bfa2a978108b5bedb5a4`.
- The following source files are byte-identical by blob SHA between the PR branch and current target:
  - `core/application/commands/phase_domain_conductor_commands.py`: `2d0fa3e7b95e71cac46eec68edb6e7b6bebe2734`
  - `core/application/services/phase_domain_conductor_service.py`: `2815fe9e307fee7c7dbca644618a92999bc5852c`
  - `core/network/network.py`: `aa59e344c1f1ef0e960357b5a789887f2a7f9869`
- Disposition: implementation is already present exactly; no patch required. This does not itself close all PT/CVT primary-earth endpoint or engineering acceptance gaps.

### PR #2010 — recovery artifact integrity and SH-12 lifecycle callback ownership

- PR state: closed, unmerged draft; branch is based on a historical #1696-derived tree and changes 351 files. Wholesale integration is unsafe.
- `core/application/recovery.py` is byte-identical between PR branch and target: `6d7fbfac8dae88bfbaa6121094528ba222e847f2`. It contains v2 checksum inspection and explicit v1 `LEGACY_UNVERIFIED` classification.
- `core/application/command_manager.py` on target retains v2 snapshot/envelope SHA-256 generation and is a later revision than the PR branch.
- `core/application/recovery_artifacts.py`, `ui/dialogs/recovery_artifact_manager.py` and `core/application/project_lifecycle.py` are later target revisions. The target lifecycle has owner-scoped activation callback registration/teardown and additional project lifecycle ownership; the recovery manager also uses an expected-path retention preview guard.
- Disposition: the stated recovery/SH-12 foundations are present in evolved form; do not cherry-pick the 351-file historical branch. Other files in that historical PR were not exhaustively reconciled by this pass.

### PR #1968 — SLD-14/15 stacked CT insertion and conductor identity

- PR state: closed, unmerged draft; branch is a large historical tree (323 changed files) with substantial divergence from the current target.
- `core/network/phase_domain_conductor_network.py` is byte-identical between branch and target: `fb84a74972f7a8f08bf4459dcdbe92fb50936a9b`.
- `core/application/ct_commissioning.py` is byte-identical: `cac9081b8f3affe34f096c1872d27a6b4c1647ea`.
- Target `core/application/services/electrical_insertion_service.py` and `core/application/services/sld_service.py` are later revisions with additional CT orientation, typed endpoint/binding, insertion rollback and SLD binding-generation work. The old branch-only snippets are not to be transplanted without method-level reconciliation.
- Disposition: preserve target's evolved source and do not cherry-pick the historical 323-file branch. Remaining SLD-14/15 lifecycle, rollback, save/reopen and engineer acceptance items stay open where recorded in the task register.

## Other already established dispositions

- PR #2035 (SLD-18 grounding/earth-neutral topology contract) is merged.
- PR #2052 (Application-owned FBD layout command) is merged.
- PR #2090 (drawing-first SLD first screen) is merged.
- PR #2123 (engineer-confirmed legacy SLD recommission) is merged.
- The SH-11 PR family #2092–#2122 was previously source-reconciled against the target; intermediate/replacement drafts are not to be replayed independently. The relevant target files were fetched and contained the corresponding mode, rendering, annotation, reconnect, symbol-transform and live-zoom paths.

## Explicit exclusions and remaining work

- Do not merge the Madhuri fork's `main` wholesale; its history is substantially divergent from the target.
- Do not cherry-pick PR #1968 or #2010 wholesale. Their historical branches carry hundreds of files and unrelated changes.
- This pass is limited to the PRs and source paths listed above. Older Madhuri PRs and the remainder of the large historical branches still require contribution-by-contribution inventory before the whole Madhuri contribution set can be marked reconciled.
- No tests, imports, compilation, lint, CI/workflows, startup/runtime, GUI, accessibility or numerical checks were run. Source fetch and blob-identity comparisons only.
- No PR merge or closure action was performed.
- `Modification_Register.txt` and the master/task registers require a separate append/update pass; no claim is made here that those registers were updated.

## Next source-reconciliation sequence

1. Continue inventorying older Madhuri PRs beyond the inspected set and identify replacement/supersession chains.
2. For each remaining PR, compare the exact source branch against the target's current file revisions; distinguish already-present, superseded, unique and unsafe historical changes.
3. Port only unique, still-valid source changes through the current Application/Core/UI ownership boundaries.
4. Update the canonical registers after the source dispositions are stable.
5. Fetch back all changed files and verify the target branch head.
