# A3.41 — Bind transformer 87T evidence to exact scheme configuration

Date: 2026-12-30
Canonical #2022 base: `345d0b5f1556dfbb194be13e8941d269b736ab3f`
Implementation branch: `protection/ansi-87t-evidence-a341-scheme-fingerprint-345d0b5f-2026-12-30`

## Finding from A3.40 review

A3.40 compared the evidence contract's aggregate Protection revision to the lifecycle's stored revision by passing the stored value back as the live value. That did not independently prove that the current differential scheme configuration was the one against which the evidence was recorded. A scheme could be deleted and recreated with the same scheme ID and copied evidence metadata, potentially preserving an ACTIVE lifecycle.

## Correction

- Adds a deterministic SHA-256 fingerprint of the full differential scheme configuration with only the adapter evidence envelope removed from metadata.
- Persists that fingerprint in the immutable lifecycle record.
- Readiness recomputes the fingerprint from the current scheme and requires an exact match before reporting EVIDENCE_COMPLETE.
- Lifecycle invalidation preserves the fingerprint as historical provenance.
- Older lifecycle records without this fingerprint remain readable but cannot qualify as EVIDENCE_COMPLETE; they project STALE and require explicit re-recording.
- Reconstructs A3.40 service integration against the latest canonical service source, not stale PR branch history.

## Safety and verification

No numerical compensation, ANSI 87T execution authorization, trip authorization or breaker operation is added. Existing fail-closed evaluation remains.
Source fetch-back and Git compare only. No tests, imports, compilation, CI, runtime, GUI, persistence round-trip, numerical checks or protection execution were performed.
