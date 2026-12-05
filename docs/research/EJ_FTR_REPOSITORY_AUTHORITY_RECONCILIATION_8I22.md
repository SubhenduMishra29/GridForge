# EJ-FTR-001 — Repository Authority Reconciliation (8I-22)

**Date:** 2026-12-05  
**Register:** GridForge Engineer Journey and Functional Traceability Register  
**Scope:** Resolve conflicting repository-authority metadata before continuing J00–J04 evidence work.  
**Target implementation repository:** `SubhenduMishra29/GridForge`  
**Target branch:** `main`

## 1. Decision

For the current GridForge engineering journey, implementation corrections, active audit/register updates, reconciled PRs and issue-closure claims are authoritative only when present in:

`SubhenduMishra29/GridForge:main`

The parallel repository `madhuri196mishra-cpu/GridForge` and historical repository `pandaraseswari03-collab/GridForge` are provenance/reference sources. Their code or audit statements may inform reconciliation, but do not constitute current implementation or closure evidence until the relevant correction is reviewed and reconciled into the authoritative repository's `main`.

This decision is consistent with the current repository README and the 2 November 2026 V2 architecture document, and with the user's previously established repository discipline.

## 2. Evidence and reconciliation performed

| File | Previous conflict | Reconciliation |
|---|---|---|
| `audit/MASTER_AUDIT_REGISTER.md` | Top-level effective-authority statement (2026-10-10) incorrectly routed current work to `madhuri196mishra-cpu/GridForge:main` and called Subhendu's repository reference-only | Replaced current routing statement with `SubhenduMishra29/GridForge:main`; retained dated historical repository references as provenance |
| `audit/ARCHITECTURE_RECONCILIATION_MATRIX.md` | Header and later paragraph contained conflicting historical/current authority statements | Reclassified the 21-Oct parallel-repository baseline as historical provenance and aligned the current authority statement to `SubhenduMishra29/GridForge:main` |
| `README.md` | Identifies the 2-Nov-2026 merged `main` baseline and distinguishes source implementation from runtime/numerical/commissioning verification | No edit required |
| `docs/architecture/GRIDFORGE_V2_ARCHITECTURE_2026-11-02.md` | Identifies `SubhenduMishra29/GridForge` and the 2-Nov-2026 baseline | No edit required |

### Main-branch commits

- Master audit register authority correction: `94dd00d435bd69ba642f239de5f455b168dc2ef5`
- Architecture reconciliation matrix header correction: `1607b31b074038498a484d34866916980c2e7b2e`
- Architecture reconciliation matrix stale-paragraph correction: `fb20972924b0584bd4894892d9d3f56c7372ef3b`

### Post-write verification

Both updated files were fetched again from `SubhenduMishra29/GridForge:main`.

- `audit/MASTER_AUDIT_REGISTER.md` blob: `615a41a932099b02ad8d22fcb894dad4b7feba83`; its current effective authority statement names `SubhenduMishra29/GridForge:main`.
- `audit/ARCHITECTURE_RECONCILIATION_MATRIX.md` blob after final correction: `22db32f8046a38682ffc729bde1ed29026726f5e` before the final historical-paragraph update; the final update commit is `fb20972924b0584bd4894892d9d3f56c7372ef3b`. Fetch again for the final blob before relying on it in later audits.

## 3. What this resolves—and what it does not

**Resolved:** Current repository routing ambiguity in the two identified top-level audit documents. New work for this journey must target SubhenduMishra29/GridForge `main`.

**Not resolved:** Historical audit findings, PR status, implementation correctness, runtime behaviour, SLD connectivity, save/reopen semantics or any issue's completion status. The master register contains historical and verification-deferred findings; those must be reconciled by exact requirement and current source before action.

No production application code was changed. No issue was closed. No PR was merged. No tests/CI or runtime verification were performed.

## 4. Consequence for the engineer journey audit

Resume J00–J04 using `SubhenduMishra29/GridForge:main` as the only authoritative implementation baseline.

Next audit task is the real SLD-to-Core connectivity path for the reference network:

1. Bus-A → breaker terminal 1.
2. Breaker terminal 2 → Bus-B.
3. Outgoing feeder from Bus-B to a representative load.
4. Confirm two distinct breaker-terminal relationships, no unintended direct Bus-A/Bus-B bypass, and switching-state-aware topology.
5. Confirm failed connection attempts are atomic and diagnostically visible.
6. Trace save/close/reopen identity and relationship preservation.

This is still an evidence task, not a presumption that the UI interaction works because Core classes exist. Do not resume the isolated Inspector audit yet.

**Disposition:** Repository authority reconciled in authoritative `main`; J00–J04 functional evidence audit remains in progress; runtime verification not performed.
