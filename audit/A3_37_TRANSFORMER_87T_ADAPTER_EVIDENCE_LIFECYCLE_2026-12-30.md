# A3.37 — Transformer 87T adapter evidence lifecycle and readiness

Date: 2026-12-30

## Scope

Adds immutable lifecycle and a read-only readiness projection for the A3.36
transformer differential compensation/supervision evidence contract.

## Implementation

- Lifecycle records bind one contract to an exact scheme, transformer identity
  and transformer incarnation, with scheme revision, monotonic lifecycle
  revision, explicit ACTIVE/INVALIDATED status and contract fingerprint.
- Explicit invalidation requires a reason and advances the lifecycle revision.
- Readiness distinguishes MISSING, STALE, INVALIDATED, UNQUALIFIED and
  EVIDENCE_COMPLETE.
- Projection checks exact contract/lifecycle/scheme/transformer identity and
  scheme revision. It does not repair or mutate evidence.
- Execution authorization is always false. Evidence completeness is not
  permission to calculate differential current, issue a trip or operate a breaker.

## Integration boundary

This is a Core lifecycle/projection primitive. It is not yet wired into
ProtectionProjectConfiguration persistence or the Application service. That
integration is a separate next step and must preserve existing scheme metadata,
transaction/undo semantics and project revision ownership. The older A3.34
association-readiness source is not assumed to exist on the current #2022 base.

## Verification

GitHub source fetch-back only. No tests, imports, compilation, CI, runtime,
GUI or numerical checks were performed.
