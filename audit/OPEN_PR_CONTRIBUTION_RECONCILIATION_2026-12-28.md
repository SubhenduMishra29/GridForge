# Open PR and Contribution Reconciliation — Preserve PR #2022 Integration Base

**Date:** 2026-12-28  
**Repository:** SubhenduMishra29/GridForge/GridForge  
**Integration base:** PR #2022 head branch `balance/engineering-workbench-continuation-2026-12-25`  
**Observed integration head at audit:** `d915276a908791d824a69ab2998c5dbade463aa1`  
**Status:** OPEN-PR INVENTORY AND RECONCILIATION PLAN — CONTRIBUTIONS NOT YET MERGED  
**Verification boundary:** GitHub PR metadata, commit lists, file lists, compare metadata and source patch inspection. No tests, imports, compilation, CI/workflows, startup, runtime, GUI or numerical checks.

## 1. Base preservation decision

PR #2022 is the integration PR; its head branch is the working base. The repository does not expose a branch named `2022` (the exact branch lookup returned not found). Do not merge PR #2022 into `main` as part of this operation. Preserve and continue on:

`balance/engineering-workbench-continuation-2026-12-25`

At the time of inspection, PR #2022 is open/Draft, has 962 commits and 239 changed files, and GitHub reports it dirty against `main`. This is not a reason to abandon the integration branch; it is a reason to keep the work isolated there and not attempt a merge to main.

The integration branch head advanced to `d915276a908791d824a69ab2998c5dbade463aa1` during the current documentation/register work. The open contributions were created against earlier snapshots of the same branch. Their base refs are the integration branch, but their recorded base SHAs are stale.

## 2. Open PR inventory

Seven open PRs were returned by the repository's open-PR search:

| PR | Contribution | Head branch | Head SHA | Changed files | Initial disposition |
|---|---|---|---|---:|---|
| #2022 | Engineering workbench balance | `balance/engineering-workbench-continuation-2026-12-25` | `d915276a908791d824a69ab2998c5dbade463aa1` | 239 | Preserve as integration base; do not merge into main in this operation |
| #2092 | Exclusive Edit/Study modes, Inspector/Study gates, menu ownership, AUX-UI-01 and workbench IA | `workbench/study-mode-enforcement-final-2026-12-28` | `e5825c2ee64cbcd795e808ede0f8b125698031b6` | 21 | High-value broad contribution; reconcile selectively against latest base |
| #2093 | Retire stale committed SLD wires after render failure | `fix/sld-stale-committed-wire-2026-12-28-v2` | `e2ae56290c38f421cde38a51794b3504133f1bb1` | 4 | Source correction is also present in #2092 commit history; avoid double integration |
| #2094 | Zoom-independent Simple Wire selection | `fix/sld-zoom-stable-wire-hit-2026-12-28-v2` | `63b2d1f34515ad261596881b39a8c805202dc9ab` | 4 | Distinct source correction; reconcile into latest base |
| #2095 | Mirrored symbol preview text parity (older branch) | `fix/sld-preview-mirror-text-parity-2026-12-28` | `a32f83cd72a5631fa4fbe6ef01f15dcd26e5fcf5` | 4 | Duplicate/older variant of #2096; do not merge independently |
| #2096 | Mirrored symbol preview text parity (newer branch) | `fix/sld-preview-mirror-text-parity-2026-12-28-v3` | `2f11636a95f0eb93fdd9a2a45d20d3c04f17d523` | 5 | Prefer this newer variant after source comparison; integrate once |
| #2097 | Draft Bus attachment transform parity | `fix/sld-bus-attachment-preview-transform-parity-2026-12-28` | `671fe33034e6ee08c4154ffeea1148b2cc515cfd` | 6 | Distinct but touches same `symbol_preview_item.py` as #2096; integrate sequentially after reconciliation |

All six contribution PRs (#2092–#2097) target the #2022 integration branch, not main. They are Draft PRs. A direct merge attempt was rejected by GitHub because the PRs are still Draft. They have not been marked ready for review or merged.

## 3. Divergence and conflict indicators

Compare metadata against the current integration branch head:

| PR | Ahead | Behind | Status | Interpretation |
|---|---:|---:|---|---|
| #2092 | 82 | 36 | diverged | Broad history with multiple reconciliation merges and source changes; not safe for blind merge |
| #2093 | 4 | 24 | diverged | Small change; duplicate source correction also occurs in #2092 |
| #2094 | 4 | 18 | diverged | Small distinct change; stale register changes must be reconciled |
| #2095 | 4 | 12 | diverged | Older duplicate of #2096 |
| #2096 | 5 | 9 | diverged | Newer text-parity variant; shared source file with #2097 |
| #2097 | 6 | 6 | diverged | GitHub reports mergeable=false / dirty; same source file as #2096 |

These counts are relative to the current branch head, not a verdict on code correctness. They demonstrate that contribution heads were prepared from earlier base snapshots and cannot be accepted as current without reconciliation.

## 4. Contribution overlap and duplicate prevention

### 4.1 #2092 and #2093

PR #2092's commit history includes:
- `ad86a55f355c21d8d8c465ae8cfd71c307cfd03d` — "Retire stale committed wire when route realization fails"
- subsequent register/audit commits recording that correction.

PR #2093 carries the same named source correction in `ui/canvas/sld_canvas_render_system.py`. Therefore integrate the renderer correction once. Preferred path is to retain the #2092 contribution's corrected implementation if it is identical/current after source reconciliation; otherwise port the superior final patch from #2093 into the latest base. Do not merge both source changes independently. The #2093 PR can be closed as superseded only after the correction is confirmed on the integration branch.

### 4.2 #2095 and #2096

Both change `ui/canvas/symbol_preview_item.py` to counter-reflect preview text so it matches committed EquipmentItem rendering. #2096 is the newer v3 branch, contains the same conceptual correction and has one additional register/facility update. Prefer one final implementation after line-level comparison. #2095 must not be merged separately. Close as superseded only after #2096's final source behavior is integrated and verified by fetch-back.

### 4.3 #2096 and #2097

Both modify `ui/canvas/symbol_preview_item.py`, but solve different issues:
- #2096: preview text orientation under mirror transforms.
- #2097: Bus attachment anchors being rotated twice.

They are complementary but overlapping. Integrate sequentially, preserving both behaviors in one source file. Do not use wholesale file replacement from either branch. Reconcile tests/acceptance notes and registers against the current branch; do not duplicate or overwrite later canonical entries.

### 4.4 #2094

The zoom-independent Simple Wire selection correction is separate in `ui/canvas/mouse_event_adapter.py`. Preserve its viewport-DIP selection tolerance, transformed scene candidate discovery and fail-closed crossing behavior. Its register changes are historical append operations; port the source correction and reconcile register content with current versions rather than merging stale register snapshots.

## 5. #2092 broad contribution review

#2092 is not only a mode-toggle UI change. It includes:
- Application-owned WorkbenchMode and command/mutation guards;
- Edit/Study restrictions across SLD, Control, Protection and Studies;
- Inspector mutation controls and Study Case workflow gates;
- toolbar/menu adaptations and duplicate menu/action ownership corrections;
- cancellation of transient previews and stopping Control scheduler before Study Mode;
- safe dirty-SLD close behavior in `main.py`;
- FBD input retention on failed Application commands;
- Protection physical-wiring navigation failure feedback and accessibility metadata;
- Phase 0 action ownership inventory and Phase 1 Main Window IA blueprint;
- multiple register and audit updates.

The safe dirty-SLD close correction is important and should be preserved: only explicit Save and explicit Don't Save may close; Cancel, Escape, window-close and unknown/no-click outcomes must preserve the dirty document.

The PR has 82 commits and 21 changed files; compare against current integration base shows 82 ahead and 36 behind. Its history includes merge commits that reconciled earlier canonical #2022 states. It must be reviewed by changed-file and source-ownership groups, not accepted as a single opaque 82-commit block. Preserve the current #2022 source where newer, selectively port missing unique corrections, and reconcile the IA/audit artifacts without overwriting the current register histories.

## 6. Recommended integration order

1. **Freeze integration base:** confirm branch head `d915276a908791d824a69ab2998c5dbade463aa1`; preserve a recovery ref/branch before any history operation.
2. **Review #2092 by functional groups:** Application mode authority/guards; MainWindow/menu routing; Inspector/Study Case UI; dirty SLD close; FBD/Protection feedback/accessibility; IA/audit documents. Identify which unique changes are absent from current base. Port/merge only those, with latest-base reconciliation.
3. **Integrate #2094:** port the isolated mouse-event selection correction and append/reconcile registers.
4. **Integrate #2096:** select the final mirrored-text parity patch.
5. **Integrate #2097:** reconcile Bus attachment geometry into the same SymbolPreviewItem implementation, retaining #2096 behavior.
6. **Resolve duplicates:** close #2093 after #2092's renderer correction is present; close #2095 after #2096's text correction is present. Record explicit supersession reasons and preserve branch heads.
7. **Final reconciliation:** fetch every changed source and register from the integration branch, compare final source behavior, update Modification Register, Workbench Facility Register and relevant SH-11/remaining-task/traceability registers. Confirm all unique PR changes are represented exactly once.
8. **Keep #2022 open against main:** do not merge it into main. The target of this integration is the #2022 head branch only.

## 7. Guardrails

- Do not force-push, reset or rewrite the #2022 integration branch.
- Do not merge a stale register snapshot over the current register.
- Do not merge #2093 and #2092's same renderer correction twice.
- Do not merge #2095 and #2096's same mirror-text correction twice.
- Do not overwrite #2096 while integrating #2097; both source behaviors must survive.
- Do not close duplicate PRs until their unique source correction is confirmed in the integration branch.
- Do not claim GUI, accessibility, runtime, tests or numerical acceptance. Existing PRs explicitly leave these open.
- Keep the no-tests/no-imports/no-compilation/no-CI/no-startup/no-runtime/no-GUI restrictions until the user authorizes those checks.

## 8. Current disposition

**Inventory complete:** 7 open PRs identified.  
**Contribution relationship analysis:** duplicate and overlapping work identified.  
**Integration base:** preserved as PR #2022 head branch.  
**Merged in this pass:** none. GitHub rejected direct merge because contributions are Draft; #2097 also reports dirty merge state.  
**Next operation:** create/confirm a recovery point, then reconcile #2092's unique changes against the latest #2022 source and port them selectively. Follow with #2094, #2096 and #2097. Close #2093/#2095 only after supersession is proven.  
**No production source changes were made during this inventory.**


[2026-12-28 — PR #2098 VIS-DRAW-04 integration] Integrated `SymbolDefinition.local_bounds` and applied the same renderer-neutral rectangle to transient SymbolPreviewItem, committed EquipmentItem and PaletteSymbolAdapter fitting. The bounds union the declared logical frame, supported primitive geometry, paint stroke expansion, committed line-hit envelope and antialias allowance. The 56×40 frame no longer under-bounds built-in line primitives reaching ±28; preview, committed scene indexing and palette fitting now share one local rectangle. EquipmentItem.shape() remains the precise hit path; symbol primitives, terminal anchors, catalogue identities, Core equipment and electrical endpoints are unchanged. All four source files fetched back. Catalogue-wide visual/clipping, high-DPI, glyph and collision-spacing acceptance remains open; no tests/imports/compilation/CI/startup/runtime/GUI/numerical checks performed.


[2026-12-28 — PR #2098 disposition] VIS-DRAW-04 canonical primitive bounds are integrated across SymbolDefinition, EquipmentItem, SymbolPreviewItem and PaletteSymbolAdapter. SH-11 matrix, SLD visualisation/wiring audit and remaining-task acceptance criteria were updated and fetched back. PR #2098 body was corrected to remove the stale claim that #2097 remained open; #2098 was then closed (not merged) because its fork base was stale and all unique source/record changes are preserved on #2022. No history rewrite or force-push. Catalogue-wide visual/clipping/high-DPI acceptance remains open.


[2026-12-28 — PR #2099 SLD Study Mode projection] Integrated `ui/editors/sld/sld_editor.py` commit `0242b3eb57e2e1c89ffcc8edc3691cf0b9261239` and extended `main.py` mode propagation/initialization in commit `c385e35c82636de9730e089995ef3b718a0cade4`. Study Mode disables the SLD Tool Shelf and Tool Settings while retaining canvas selection/navigation, Project Explorer and Inspector access. The SLD editor receives the same Application-owned mode as Control, Protection, Study Editor and Study Case panel; no new mode owner or command authority was added. Engineer Journey, SH-11 reference matrix and remaining-task acceptance entries updated. Source fetch-back only; SLD read-only GUI/keyboard/shortcut acceptance remains open. No tests/imports/compilation/CI/startup/runtime/GUI/numerical checks performed.


[2026-12-28 — PR #2099 disposition] SLD Study Mode presentation correction is integrated and fetched back on the #2022 working branch. `SLDEditor.set_workbench_mode()` gates Tool Shelf/Tool Settings while preserving SLD inspection/navigation; main.py projects the Application-owned mode into the SLD editor during transitions and initial composition. Engineer Journey, SH-11 matrix and remaining-task records were updated. PR #2099 was closed (not merged) after verification; no fork history was merged or rewritten. Read-only SLD GUI/keyboard/shortcut acceptance remains open.


## Final open-PR inventory and #2022 preservation — 2026-12-28

- Open PR inventory rechecked after contribution reconciliation: **#2022 is the only remaining open PR** in `SubhenduMishra29/GridForge`.
- PRs #2092, #2093, #2094, #2095, #2096, #2097, #2098 and #2099 were closed without merging their fork histories after their unique reviewed source/audit contributions were selectively integrated into the #2022 working branch. #2095 was a duplicate of #2096. #2093/#2094/#2096/#2097/#2098/#2099 each have their distinct SH-11 source and acceptance records.
- #2022 remains open/Draft against `main`; do not merge it into `main` as part of this work. GitHub reports `mergeable=false` / `mergeable_state=dirty` against `main`. This is an integration-base condition, not a reason to rewrite/reset the branch. Preserve history and reconcile the base delta as a separate explicit step; do not use mergeability as permission to force or rewrite the integration branch.
- All source and register changes in this pass were fetched back. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, keyboard, screen-reader or numerical checks were run. Visual/interaction acceptance and the five-commit base reconciliation remain open.


## 2026-12-29 — Fresh PR inventory and base reconciliation addendum

The 2026-12-28 inventory is historical; this addendum records the latest repository state.

- Open PR search across `SubhenduMishra29/GridForge`, `madhuri196mishra-cpu/GridForge` and `pandaraseswari03-collab/GridForge` returned only root PR #2022. The two contributor repositories returned no open PRs. PR #2022 remains open/Draft against main and remains the canonical integration container.
- Compared #2022 head `ecfb02d1fd2f5962c715fc8a3b30142df8febd4e` with main `6330c1bdd9372c98da2ffa7d25b50fa8ac430527`. Main had five commits not yet in the branch. Three affected paths (`core/plugin_sdk/host.py`, `core/plugin_sdk/isolated_container.py`, `plugins/dwg_export/composition.py`) were byte-identical. The other two were reviewed: the #2022 DrawingManagerDialog has the main stale-scope invalidation plus a later shared action-error invalidation helper; the #2022 DWG README carries the schema-4 per-sheet extents/orientation and viewport-fit contract, superseding main's schema-3-only description.
- Created merge commit `1baf24c67e53043d8aa3928ef9149e502db2903e` with #2022 as first parent and main as second parent, retaining the reconciled #2022 tree. No force-push or history rewrite. Compare now reports ahead=1277, behind=0. #2022 remains Draft; mergeability/acceptance is not inferred from the compare result.
- Closed/unmerged PR disposition spot-check: #2062/#2069 RETAIN changes were transferred through merged #2068; #2030/#2032/#2037 through merged #2042; #2019 through merged #2045; #2026 through #2038; #2028 through #2039; #2076/#2077/#2078 were superseded by #2082 and selective #2079 reconciliation; #2033 DWG paths were already identical; #2083/#2084 changes are represented in the current branch; #2065 is explicitly titled as integrated into #2022. Do not reintroduce stale branch histories or duplicate changes.
- Next: continue SLD B5.2 with authoritative child ApplicationResult retention and exact incarnation fencing, then B5.3 branch replacement validation. Source/history inspection only; no tests/imports/compilation/CI/workflows/startup/runtime/GUI/ODA/security/numerical checks. Engineering acceptance remains pending.
