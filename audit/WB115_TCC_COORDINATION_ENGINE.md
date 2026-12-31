# WB-115 — Multi-device TCC coordination engine

## Implemented source boundary

- Application-owned projection composes validated provider-produced device curves with the existing `ProtectionStudyResult` and its `ProtectionCoordinationReport` grades.
- Every curve retains its canonical device identity, device family, optional exact Protection function identity, optional breaker identity, provider/characteristic identity and source evidence identifiers.
- The projection is bound to the exact Protection Study UUID, project ID, model revision and topology revision.
- Multi-device curves are aggregated without duplicating relay characteristic arithmetic or recomputing CTI. The existing Protection coordination grader remains authoritative for pair/scenario outcomes.
- Missing curves for any graded Protection function fail closed. Measurement-snapshot-only Studies cannot be used as fault TCC coordination evidence.
- Log-axis bounds are derived from the provider's validated positive current/time samples. No interpolation or extrapolation is performed.

## Existing evidence composition

- Nominal operating times, available CTI, required CTI and configured breaker clearing-time values are projected from the existing Protection Study coordination grades.
- Manufacturer/test timing envelopes and their evidence references remain attached to those grades. The projection surfaces an explicit diagnostic when tolerance evidence was not assessed.
- A configured breaker clearing-time number is not reclassified as a commissioned breaker timing test. No breaker timing test/commissioning evidence authority was found in the current V2 source path during this batch. Binding a commissioned breaker timing record remains blocked until its canonical Application-owned evidence record and lifecycle are identified or implemented; no test record is synthesized here.
- The Study remains non-operating. TCC projection does not issue trip commands or mutate breaker state.

## Verification boundary

- Added focused source tests for multiple curves, Protection function coverage, measurement-only Study refusal and exact relay function identity.
- Tests, imports, compilation, CI, runtime, numerical and GUI checks were not run in this batch. Source is committed but remains unaccepted pending those checks and end-to-end workbench wiring.
