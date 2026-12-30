# A3.28 — Transformer Differential Protection Fail-Closed Boundary
Date: 2026-12-30
Baseline: canonical PR #2022 head `e99bf0020c8fbd5027184c0169c56b411af981f1`
Contribution branch: `protection/ansi-87t-fail-closed-2026-12-30`

## Finding
The generic differential scheme model permits `protected_object_type="transformer"`, but the generic kernel does not implement transformer winding/vector-group compensation, ratio correction, or transformer-specific supervision. A zero-valued phase-compensation map previously allowed this incomplete case to proceed through the generic calculation.

## Implemented
- The Core differential evaluator now rejects every transformer-protected scheme with an explicit unsupported-adapter error, regardless of whether configured phase compensation is zero.
- The Application protection service rejects transformer ANSI 87 evaluation early with `PROTECTION_87T_ADAPTER_UNAVAILABLE`, before sample validation and generic arithmetic.
- Existing bus/line/generator/motor/reactor differential paths are unchanged by this guard.

## Deliberately not implemented
No vector-group compensation, winding/CT mapping, ratio correction, inrush or overexcitation restraint, CT saturation supervision, trip logic, or numerical characteristic was invented. Those require explicit transformer and relay contracts and verified project data.

## Verification boundary
Source inspection and fetch-back only. No tests, imports, compilation, CI/workflows, startup, runtime, GUI or numerical checks were run.
