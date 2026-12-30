# A3.42 — Transformer 87T CT evidence snapshot

Date: 2026-12-30
Canonical baseline: SubhenduMishra29/GridForge `balance/engineering-workbench-continuation-2026-12-25` at `62019ce756e845199106a2423e6765a836c8aece`

## Scope

Added an immutable, deterministic snapshot primitive for the exact live CTs referenced by an explicitly supplied transformer differential scheme binding set. The snapshot records each CT's stable identity and equipment incarnation, primary/secondary nameplate ratings, ratio, physical polarity, in-service state, explicit P1/P2 primary-side association, primary-component topology fingerprint, source endpoint, current commissioning record and retained commissioning history.

The builder resolves each binding's CT ID against the caller-supplied authoritative Core CT mapping. Missing/replaced or wrong-type CTs are rejected; no replacement is inferred. It compares persisted commissioning identity, ratio, ratings and polarity against the live CT. Schema-v1 commissioning remains legacy-unqualified.

## Integrity

The complete ordered snapshot is serialized as canonical JSON (sorted keys, compact separators, finite numeric values only) and SHA-256 fingerprinted. The snapshot is immutable and read-only. A changed CT incarnation, nameplate, polarity, service state, P1/P2 association, source endpoint, commissioning record or commissioning history changes the fingerprint.

## Boundaries and remaining integration

- This is a snapshot primitive only. It does not persist the fingerprint into the A3.41 lifecycle record or wire the builder into the Application readiness projection yet.
- It does not infer or replace the A3.30 transformer winding/HV-LV association contract. Winding-side association reconciliation remains a required integration step.
- It does not authorize ANSI 87T numerical compensation, evaluation, trips or breaker operation.
- It does not create, approve, revoke or modify commissioning evidence.
- Application integration must capture the snapshot fingerprint when evidence is recorded and recompute it from the live authoritative CT/binding state during read-only readiness projection. Any mismatch must project STALE/UNQUALIFIED without mutation.

## Verification

Source was committed to a dedicated Madhuri fork branch based on the exact canonical SHA above. No tests, imports, compilation, CI, runtime, GUI, persistence round-trip, numerical or protection execution checks were run.
