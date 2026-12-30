# A3.29 — Transformer Differential Compensation Contract Definition
Date: 2026-12-30
Canonical source baseline: SubhenduMishra29/GridForge PR #2022, head e99bf0020c8fbd5027184c0169c56b411af981f1
Related safety contribution: PR #2130 (A3.28 fail-closed boundary; separate open Draft contribution).

## Objective
Define the minimum evidence and ownership contract required before an ANSI 87T adapter may normalize winding currents and call the generic differential kernel. This is a contract definition, not a numerical compensation implementation.

## Existing authoritative inputs found

| Required domain | Existing owner | Source finding | Adapter consequence |
|---|---|---|---|
| Transformer identity and electrical model | Core `Transformer` | Two-terminal model, rated MVA, explicit impedance basis, HV/LV winding connection fields, terminal roles and optional vector-group configuration. | Resolve exact live transformer identity/incarnation and both winding terminals from the canonical Network. |
| Vector group | Transformer vector-group plugin / Core vector-group configuration | Plugin parser supports common two-winding IEC notation and exposes clock position; it describes phase displacement but leaves numerical sign interpretation to network/solver convention. | Do not derive relay correction from `clock × 30°` alone. Require a declared and verified adapter convention tied to winding order and current reference directions. |
| CT nameplate and physical polarity | Core `CurrentTransformer` | Explicit primary/secondary rated currents, ratio, P1/P2 physical polarity and service state. | Use authoritative CT ratings and polarity; reject missing, stale, uncommissioned or mismatched CT evidence. |
| CT zone membership | Protection project configuration / measurement bindings | Explicit binding membership and current directions exist; Application validates primary-side topology association. | Prove each CT belongs to the correct transformer winding boundary and that the complete zone is represented. |
| Measurement basis | MeasurementChannel + Application qualification | Differential samples are three-phase RMS phasors and Application currently requires primary-current normalization and a common `PRIMARY_AMPS` basis. | Adapter must publish a single explicit relay reference basis and preserve source provenance. |
| Differential characteristic | Protection settings / generic kernel | Generic kernel supports restraint method, slopes, breakpoints and high-set pickup; transformer compensation and waveform supervision are outside its scope. | Do not treat generic settings as a complete 87T relay model. |

## Required adapter contract — mandatory evidence

1. **Protected equipment identity**
   - Exact transformer ID and equipment incarnation.
   - Transformer must be the active canonical Network object and in service.
   - Exactly the supported winding topology must be established. Current Core transformer is two-terminal; do not silently model a tertiary or multi-winding transformer.

2. **Winding definition**
   - Explicit HV and LV winding identity and terminal association.
   - Rated winding voltages and transformer rated MVA from authoritative equipment data.
   - Explicit winding connections, neutral availability/grounding where relevant, and validated vector-group configuration.
   - Cross-check Core winding fields against vector-group configuration; disagreement or missing evidence blocks evaluation.

3. **CT association**
   - Explicit CT-to-winding association for every differential boundary.
   - Exact CT incarnation, P1/P2 orientation, rated primary and secondary currents, polarity, channel association and commissioning evidence.
   - Complete phase set and complete zone boundary; reject duplicate, missing, ambiguous or out-of-zone CTs.
   - Do not infer CT association from display names or proximity.

4. **Compensation and reference basis**
   - A separately specified, versioned compensation convention must state winding order, phase sequence, current direction, CT polarity treatment, ratio normalization and phase-shift sign convention.
   - Ratio correction must use declared transformer and CT ratings; no inferred nameplate values.
   - Vector-group phase displacement must be reconciled with the actual solver/network convention before use.
   - Any zero-sequence removal/injection treatment must be explicit and supported by winding connection and grounding evidence.
   - The adapter must produce auditable per-winding/per-phase normalized phasors on one common relay reference basis.

5. **Supervision and operating characteristic**
   - Inrush restraint/blocking, overexcitation supervision and CT saturation handling must be explicit capabilities/configuration, not implicit generic-kernel behavior.
   - Manufacturer/relay-specific settings, thresholds, harmonics, timers, slopes and high-set behavior must be provided from approved configuration. No defaults or thresholds are invented.
   - Missing required supervision must prevent an execution-ready 87T claim.

6. **Output and provenance**
   - Evaluation report must identify transformer/incarnation, scheme revision, CTs/channels, winding associations, compensation contract/version, reference basis, source scenario/topology revision/sample timestamp, and each applied supervision state.
   - Protection decision and trip/action mapping remain in existing Protection/Application authorities; the transformer model must not own relay or breaker behavior.

## Fail-closed acceptance criteria
The adapter may be enabled only when all required evidence is present, internally consistent, current for the live equipment/configuration revision, and accepted by Application validation. Any unresolved vector group, winding/CT association, polarity, rating, normalization, supervision or stale provenance blocks evaluation. A generic differential calculation must never be relabelled as complete transformer differential protection.

## Explicit exclusions
- No vector-group clock-to-relay sign assumption.
- No automatic CT ratio selection or current-direction inference.
- No invented ratio/phase compensation matrices.
- No assumed zero-sequence cancellation.
- No vendor-neutral inrush, overexcitation or CT-saturation threshold.
- No trip operation or breaker mutation in the numerical kernel.
- No tertiary-winding behavior until the authoritative multi-winding transformer model exists.

## Implementation order
A. Resolve and validate transformer/winding/CT associations against canonical Network.
B. Introduce a versioned immutable compensation contract with explicit winding reference, ratios, phase sequence, polarity and sign convention.
C. Implement transformer adapter only after the project's solver convention and verified data mapping are established.
D. Add explicit supervision contracts and relay-specific settings.
E. Produce provenance-rich reports and integrate through existing Protection/Application action authority.

## Verification boundary
Source inspection and contract documentation only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI or numerical checks were run.
