# A3.24 — Physical sensor interface and installation join

Date: 2026-12-29  
Working branch: `balance/engineering-workbench-continuation-2026-12-25`

## Implemented

- Extended `MeasurementChannelConfigurationReadModel` to expose the canonical `MeasurementSourceReference` mapping and `source_installation_id` without exposing Core source objects.
- `MeasurementChannelReadService.configuration()` now projects both electrical Core terminal references and non-electrical physical source/interface references as distinct fields.
- `Application.read_instrumentation_acquisition_status()` now validates the project instrumentation aggregate's project ID and activation generation before joining physical source data.
- For each Core RTD/Thermocouple channel with a physical source reference, the join resolves:
  - exact `MeasurementSourceReference.source_id` against the Core sensor ID;
  - source family against the canonical `PhysicalMeasurementSource`;
  - exact interface ID;
  - exact `source_installation_id`;
  - installation source/interface identity;
  - analog temperature quantity, unit, signal type and any declared phase.
- The join reports explicit unresolved/mismatch statuses instead of inferring an interface or installation from names, list order, quantity similarity, or channel labels.
- Physical source status is now a prerequisite for `ACQUISITION_READY`. Only `PHYSICAL_SOURCE_VALIDATED` or an explicitly validated Core terminal source path can pass this gate.
- Physical source family, interface, quantity, unit, installation, monitored equipment and monitored point are displayed in the Instrumentation workspace.
- Candidate channels without a profile are also discovered through their exact physical source reference so they can be shown as `PROFILE_MISSING` rather than disappearing from the projection.

## Ownership boundaries

- Core RTD/Thermocouple equipment and Core terminals remain the electrical equipment/terminal authority.
- `ProjectInstrumentationCollection` remains the authority for non-electrical physical source interfaces and source-to-monitoring-point installations.
- `MeasurementChannel` remains the logical signal authority; its physical source reference is not converted into an electrical EndpointReference.
- This join does not synthesize Core terminals, create source interfaces/installations, or claim cable continuity.
- Physical temperature lead routing and receiver/interface continuity remain owned by `TemperatureInstrumentService` + `InstrumentationWiringService`; their dedicated per-instrument read projection is the next task.

## Verification

- Source fetch-back only. No tests, imports, compilation, lint, CI/workflows, startup/runtime, GUI, accessibility or numerical checks were run.
