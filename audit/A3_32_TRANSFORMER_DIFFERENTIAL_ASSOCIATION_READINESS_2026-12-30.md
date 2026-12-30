# A3.32 — Transformer differential association readiness projection

Date: 2026-12-30
Canonical baseline: PR #2022 head `5808904799053657ee3efe8880225080721169be`.

## Purpose

Define the fail-closed, read-only readiness boundary that must sit between explicit transformer winding-to-CT association evidence and any future transformer ANSI 87 compensation adapter. This contribution is a contract and integration gate, not an executable projection: A3.30 and A3.31 remain separate open pull requests and are not both present on this baseline.

## Required evidence inputs

The eventual Application-owned projection must reconcile, without creating a second authority:

1. The active differential scheme and exact protected Transformer identity/incarnation in the authoritative Core Network.
2. The A3.30 resolver output for each explicitly declared HV/LV winding and phase, including exact winding terminal role, CT identity/incarnation, P1/P2 side, polarity, nameplate ratio and current direction.
3. The existing live CT primary-side topology validation and authoritative ProtectionMeasurementBinding / MeasurementChannel association.
4. The A3.31 lifecycle record for the exact binding, including ACTIVE status, revision and snapshot fingerprint, checked against the live A3.30 association snapshot.
5. Current equipment service state and applicable physical commissioning/measurement qualification evidence. Study-model validation must remain a separate status and must not be inferred from physical commissioning.

## Projection contract

The projection is read-only and returns one immutable result per expected winding/phase association, plus an overall scheme result. Each result includes binding ID, winding side, phase/sequence, CT ID, lifecycle revision/fingerprint when present, readiness state and stable diagnostic codes.

Permitted per-association states:
- READY — all required live association, topology, lifecycle and measurement evidence agrees.
- MISSING — required explicit evidence or association is absent.
- STALE — identity/incarnation, topology, equipment state or snapshot no longer matches.
- INVALIDATED — lifecycle record explicitly invalidated.
- AMBIGUOUS — duplicate or conflicting association evidence prevents unique resolution.
- UNQUALIFIED — physical measurement/commissioning evidence is not qualified for the intended protection use.

Overall scheme readiness is READY only when the required HV and LV phase sets are explicitly declared, complete and mutually consistent, every association is READY, and no diagnostic remains. Missing or unknown phase requirements must not be guessed from ordering, labels or a conventional three-phase assumption.

## Invalidation and revision rules

- Any change to transformer/CT incarnation, winding terminal role, CT P1/P2 side, polarity, CT nameplate rating/ratio, primary-side topology, phase membership, binding identity, channel qualification or service state makes the prior readiness result stale and requires reconciliation.
- An INVALIDATED lifecycle record cannot be treated as READY. A new verified lifecycle revision is required.
- The projection never repairs associations, writes lifecycle records, changes equipment, modifies topology, qualifies channels, or operates protection.
- Readiness is computed from current authoritative state; a cached result must be revision/fingerprint-bound and invalidated when any input changes.

## Protection boundary

A READY association projection is necessary but not sufficient to enable transformer 87T evaluation. It does not implement vector-group/phase compensation, ratio normalization, zero-sequence treatment, inrush or overexcitation supervision, CT saturation supervision, relay manufacturer settings, trip logic or breaker mutation. The generic differential kernel remains fail-closed for transformer schemes until the dedicated adapter and all required contracts are implemented and reviewed.

## Integration blockers

- PR #2132 (A3.30) is based on an older #2022 head. The current #2022 head has one additional commit affecting `core/application/application.py`; the A3.30 resolver is not present on this branch.
- PR #2133 (A3.31) is based on the exact #2022 head but remains a separate open Draft PR; its lifecycle module is not present on this branch.
- Therefore no executable projection is added here. Implementing against guessed APIs or duplicating either authority would be unsafe. Integrate only after A3.30 is rebased/reconciled and A3.31 is accepted onto the same baseline.

## Verification

Repository metadata and PR patches were inspected. No tests, imports, compilation, CI/workflows, startup, runtime, GUI or numerical checks were run.
