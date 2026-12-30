# A3.40 — Selective transformer ANSI 87T evidence reconciliation

Date: 2026-12-30
Canonical #2022 base: `a15328c8b92f04f714339937f6beaf67cc43c212`
Implementation branch: `protection/ansi-87t-evidence-a340-reconciled-a15328c8-2026-12-30`

## Reconciliation

- Started a fresh Madhuri fork branch from the exact canonical #2022 commit above; no stale branch history was merged or rebased wholesale.
- Carried forward the A3.36 typed compensation and supervision evidence contract and A3.37 lifecycle primitive as standalone Core protection modules.
- Carried forward A3.38 canonical JSON persistence and SHA-256 contract fingerprinting in the existing `DifferentialProtectionSchemeConfiguration.metadata` envelope.
- Reintegrated A3.38 transactional record/invalidate operations and A3.39 live Core Transformer identity readiness projection into the latest canonical Application service source.
- Preserved the canonical service's other current responsibilities and source changes. Generic differential-scheme updates retain the historical evidence envelope and invalidate its ACTIVE lifecycle.
- Live identity is resolved using the canonical Network identity registry and the Core Transformer type; a missing or unqualified equipment incarnation cannot produce EVIDENCE_COMPLETE.
- No numerical compensation adapter, ANSI 87T execution enablement, trip authorization or breaker operation is introduced. The existing fail-closed boundary remains the safety boundary.

## Verification and limitations

- Source fetch-back and Git compare only. No tests, imports, compilation, CI, runtime, GUI, persistence round-trip, numerical checks or protection execution were performed.
- The readiness projection relies on the existing owning scheme-update path to invalidate evidence after edits; no independent per-scheme revision authority was introduced.
- This contribution remains Draft and requires engineering review before merge.
