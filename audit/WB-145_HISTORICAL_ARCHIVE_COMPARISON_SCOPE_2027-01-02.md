# WB-145 — Historical Study Archive Comparison Scope Correction

**Date:** 2027-01-02  
**Branch:** `balance/engineering-workbench-continuation-2026-12-25`

## Finding

The canonical Study comparison read service already records both source activation generations and reports the comparison scope. It also re-resolves caller-supplied archived read models by exact archive record identity and requires verified archive integrity before numeric comparison.

However, the archive resolver incorrectly compared an archived record's original activation generation with the *current* project activation passed by the Reports workspace. This blocked otherwise valid historical archive comparisons after a project was reopened in a later activation, even though the archived record remained in the same project and its original activation provenance was intact.

## Correction

Updated `StudyReadService.compare_study_results()`:

- Live Study results remain fenced to the current project activation generation.
- Archived Study results are fenced to the same project identity, but are re-resolved using the archive record's own immutable activation generation.
- UUID-only archive selections are resolved from the active project's archive without imposing the current activation generation; the persisted record supplies its original generation.
- The archive repository remains the authority for exact record lookup and verification. Unverified/invalid archive records still fail closed before numerical comparison.
- Comparison results retain `same_activation_generation`, `comparison_scope` and provenance diagnostics. Cross-generation comparisons are not relabelled as same-generation evidence.

## Result

Historical archive records from the same project can now be compared after reopen without rewriting their source activation. Current live results remain scoped to the active generation. The existing comparison compatibility and engineering-base checks remain authoritative; no numeric values are inferred or interpolated.

## Status

**WB-145 source correction implemented; overall WB-145 remains PARTIAL.**

Further source work remains for complete comparison report-catalog lineage, genuinely managed long-running progress/cancel where required, print/PDF/pagination and remaining Breaker-current/Zone/TCC package presentation.

**Verification:** source fetch-back/static inspection only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI, archive mutation, save/reopen, keyboard/screen-reader, numerical or engineering checks were run.
