# A3.23 — Adapter lifecycle events and producer health projection

Date: 2026-12-29  
Working branch: `balance/engineering-workbench-continuation-2026-12-25`

## Implemented

- Added immutable Application event `AcquisitionAdapterChanged` with operation, source ID, adapter ID, project ID and activation generation.
- `AcquisitionRuntimeService` now exposes an Application-composition binding for a semantic event publisher.
- Successful adapter registration publishes `registered`; removal of an adapter registered in the current project activation publishes `unregistered`. A stale-generation adapter removal does not publish an event into the current project scope.
- The composition root binds runtime lifecycle notifications to the canonical ApplicationEventBus.
- InstrumentationWorkspace subscribes to adapter lifecycle changes and refreshes its existing joined acquisition projection automatically.
- Extended acquisition status item read models with trusted-clock sample age.
- Application status reads call `AcquisitionHealthService.evaluate_channels()` and join health by exact MeasurementChannel ID. The read returns `HEALTH_UNAVAILABLE` rather than claiming ready if health evaluation is not available.
- Added detached acquisition diagnostic read DTOs. Current project channel diagnostics are joined into the acquisition status read model and the latest channel diagnostic is displayed in Instrumentation.
- Acquisition diagnostics now retain project ID and activation generation at creation. The diagnostics accessor returns only entries for the current MeasurementChannelService project activation, preventing same-ID channels in a later project from inheriting stale diagnostic history.

## Scope and semantics

- Adapter events are runtime lifecycle facts; they do not modify persisted profile definitions, Core equipment, physical wiring, or MeasurementChannels.
- Sample age is calculated by the existing trusted AcquisitionHealthService clock and is not inferred from wall-clock UI time.
- Health evaluation remains on-demand; this change does not introduce a background polling timer or select an acquisition cadence.
- Diagnostic history remains bounded by the existing diagnostic limit and is filtered to the active project generation.
- Acquisition readiness remains distinct from field commissioning, calibration acceptance, and Control signal qualification.

## Remaining

- Join the physical source-interface/terminal/wiring inventory to the acquisition status using exact Core sensor and source-reference identity; do not synthesize a source interface from a terminal or infer physical connectivity.
- Add Control consumer mapping and expose only explicitly commissioned/qualified channels in Control signal pickers.
- Define and implement diagnostic acknowledgement/clear lifecycle and operator navigation without losing audit history.
- Complete adapter lifecycle, stale diagnostic isolation, freshness and end-to-end engineer workflow acceptance after tests/runtime/GUI checks are authorized.

## Verification

- Source fetch-back only. No tests, imports, compilation, lint, CI/workflows, startup/runtime, GUI, accessibility or numerical checks were run.
