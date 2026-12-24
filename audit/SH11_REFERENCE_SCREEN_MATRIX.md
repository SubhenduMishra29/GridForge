# SH-11 — 57-image reference-to-screen family matrix

**Status:** preliminary visual-family inventory; not a screen-by-screen product comparison.

## Archive identity and handling

- Source: Library file `57-images.zip`.
- Archive entries: 57.
- Unique image payloads: 54 (SHA-256 deduplication).
- Duplicate pairs by archive ordinal: 29/30, 35/36, 51/52.
- Review method: five contact sheets, with all 54 unique images visually inspected at contact-sheet scale.
- Archive filenames are opaque generated names; ordinal numbers below refer to the archive's stable sorted extraction order for this review, not original `chart-N` names.
- Contact-sheet scale is sufficient to classify broad screen families, but not to verify small labels, detailed control states, typography, or exact interaction behavior.

## Preliminary reference families

| Family | Unique image ordinals | Visual evidence represented | GridForge source surface to compare | Current source inventory | Status |
|---|---|---|---|---|---|
| Electrical SLD / network modelling | 2, 4, 6, 8, 13, 18, 19, 22, 24, 26, 29, 31, 32, 35, 38, 39, 40, 44, 46, 49, 50, 52 | Single-line diagrams, network canvas, equipment/property sidebars, project tree, topology views, contextual tool areas | `ui/editors/sld/`, `ui/canvas/`, `ui/panels/default_panels.py`, `ui/main_window.py` | Source surfaces exist; prior SH-11 token work covers shared hierarchy and SLD contextual strip | NOT COMPARED SCREEN-BY-SCREEN |
| Protection settings / TCC / coordination | 3, 5, 9, 12, 16, 17, 27, 28, 34, 41, 45, 51 | Relay setting tables, grading matrices, time-current curves, coordination plots and protection reports | `ui/protection/protection_workspace.py`, `ui/protection/protection_engineering_panels.py` | Protection workspace, Function Catalogue, TCC and Coordination panels inventoried and spacing-tokenized | NOT COMPARED SCREEN-BY-SCREEN |
| Control / ladder / function-block logic | 1, 11, 14, 15, 20, 42, 47, 54 | Ladder rungs, function-block diagrams, logic networks, control authoring and execution/monitoring surfaces | `ui/control/control_workspace.py`, `ui/control/control_toolbar.py` and Control canvas/panel composition | Control workspace source surface exists; token work covers toolbar and inspector/canvas bounds | NOT COMPARED SCREEN-BY-SCREEN |
| Studies / transient / analytical plots | 7, 23, 43 | Study result windows, transient waveform plots, simulation playback/result views | `ui/workspace/engineering_workspace_tabs.py`, `ui/panels/transient_result_view.py`, study result panels | Results/transient layouts inventoried; shared spacing and chart-height tokens present | NOT COMPARED SCREEN-BY-SCREEN |
| Project, library, result tables and reports | 10, 21, 25, 30, 33, 36, 37, 48, 53 | Equipment/library catalogues, project lists, tabular study/protection results, reports, administration/configuration and dense editor panels | `ui/workspace/engineering_workspace_tabs.py`, `ui/panels/study_cases_panel.py`, `ui/panels/default_panels.py`, report/catalogue and library panels | Relevant workspace/panel sources exist; some table and report surfaces already use shared tokens | NOT COMPARED SCREEN-BY-SCREEN |

## Comparison protocol and boundaries

1. Establish the exact GridForge screen/workspace corresponding to each reference image; do not infer a one-to-one match from broad visual similarity.
2. Compare information hierarchy, region allocation, density, typography, spacing, control affordances, table/chart readability, and diagnostics placement.
3. Record each discrepancy with reference ordinal, actual source path/class, observable difference, engineering impact, proposed presentation-only correction, and acceptance evidence.
4. Do not copy third-party logos, product identity, or proprietary visual branding.
5. Do not change splitter geometry, user-resized dimensions, engineering behavior, data contracts, chart sampling, playback timing, or control routing merely to imitate a reference.
6. Make source corrections only when a concrete discrepancy is tied to an identified GridForge screen.
7. Keep SH-11 PARTIAL until the mapped screen comparisons and authorized GUI acceptance are complete.

## Explicit limitations

- This matrix is a preliminary classification of all unique reference images, not proof that each has been matched to an exact GridForge screen.
- Contact-sheet inspection does not support pixel-level assessment or reading small labels. Open individual originals for detailed comparison as each screen is reviewed.
- No GUI was launched and no screenshots of the current GridForge application were captured.
- No tests, imports, compilation, lint, CI/workflows, startup/runtime or numerical checks were performed.
