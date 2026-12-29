# A3.21 — Atomic RTD/Thermocouple channel and acquisition-profile authoring

Date: 2026-12-29  
Working branch: `balance/engineering-workbench-continuation-2026-12-25`

## Implemented

- Added `CreateTemperatureMeasurementChannelCommand` with an explicit Core sensor source, channel definition, and typed acquisition-profile declaration.
- Added the `measurement.create_temperature_channel` handler to the existing MeasurementChannel Application command boundary.
- The handler creates the temperature MeasurementChannel through `MeasurementChannelService.create_temperature_channel()`, then validates/installs the typed profile through the Application-owned `AcquisitionProfileRegistry`.
- Both mutations participate in the same command Transaction. The profile registry snapshot is registered for rollback; the channel service registers its own channel-collection rollback. A profile validation failure therefore cannot leave a committed orphan channel.
- The command rejects mismatched channel/profile source identity, channel identity, producer identity, or unsupported profile kind before execution.
- Existing service validation still requires explicit source terminal, TEMPERATURE signal type, phase NONE, engineering unit, producer ID, trusted timestamp domain, scale, polarity, and positive stale-after duration.
- The profile registry continues to validate RTD wiring/type or Thermocouple type against the actual Core sensor, plus explicit CVD / thermocouple conversion coefficients, operating range and optional versioned calibration.
- Added explicit `adapter_id` to newly authored sensor profiles. `AcquisitionRuntimeService.register_adapter()` now rejects a runtime adapter whose ID differs from the declared profile adapter ID.
- Existing persisted profiles without adapter IDs remain loadable for compatibility, but they cannot register a live RTD/Thermocouple adapter until explicitly recommissioned with an adapter identity.
- Added the command to instrumentation revision tracking and the Application `MeasurementChannelChanged` semantic event path.
- Moved AcquisitionProfileRegistry construction before initial CommandManager composition; the handler closes over the single Application-owned registry and active lifecycle Network provider.

## Ownership and safety boundaries

- No MeasurementChannel is created when an RTD/Thermocouple Core object is merely inserted. Creation occurs only through the explicit command.
- Physical RTD/Thermocouple Core terminals remain owned by Core and physical wiring remains owned by `InstrumentationWiringService`.
- The logical MeasurementChannel is a scalar engineering signal and is not a duplicate physical terminal or a Control FBD port.
- Adapter objects and signed producer attestations remain runtime-only; only the explicit expected adapter identity is part of the declarative profile.
- Control continues to consume valid MeasurementChannels through the existing signal-mapping boundary.

## Remaining

- Provide an engineer-facing form/editor for this command with validated RTD and Thermocouple parameter sets, adapter selection, units, freshness and calibration provenance.
- Add a joined project read model for Core sensor, physical source interface/wiring, MeasurementChannel, profile, adapter registration/health and Control consumers.
- Show commissioning/availability/freshness status in Instrumentation and ensure Control source pickers expose only commissioned channels.
- Define the approved thermocouple coefficient-standard provenance and calibration evidence requirements.
- Complete project-switch, failure/rollback, undo/redo and end-to-end commissioning acceptance after tests/runtime/GUI checks are authorized.

## Verification

- Source fetch-back only. No tests, imports, compilation, lint, CI/workflows, startup/runtime, GUI, accessibility or numerical checks were run.
