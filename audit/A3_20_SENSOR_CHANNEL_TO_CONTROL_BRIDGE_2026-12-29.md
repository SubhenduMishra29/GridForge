# A3.20 — Sensor acquisition identity and Control signal bridge

Date: 2026-12-29  
Working branch: `balance/engineering-workbench-continuation-2026-12-25`

## Source findings

- Control FBD/ladder logic does not consume physical Core Terminal objects as scalar signal values. Its existing Application signal-mapping boundary consumes immutable MeasurementChannel read models; the Control Inspector already lists active MeasurementChannels as signal sources.
- Core RTD/Thermocouple terminals remain physical signal-wiring endpoints. They are not Control component ports and must not be copied into the Control graph or turned into synthetic Control components.
- `AcquisitionProfileRegistry` already supports RTD and Thermocouple profiles tied to the canonical Core sensor identity and requires a TEMPERATURE MeasurementChannel with Celsius engineering units.
- `AcquisitionRuntimeService.run_profile()` authenticates the adapter envelope against the profile source ID and channel ID. `MeasurementChannelService.publish()` independently authenticates the producer against the channel's configured `producer_id`.
- Before this correction, `AcquisitionProfileRegistry._validate_channel()` checked only temperature signal type and Celsius unit. It did not enforce the producer identity equality required by those two downstream authentication boundaries.

## Implemented correction

- RTD/Thermocouple profile activation now requires `channel.producer_id == configuration.sensor_id`.
- A mismatched producer/profile identity fails closed during profile registry validation, before the profile can be activated.
- This does not create a MeasurementChannel, acquisition profile, adapter, or Control binding automatically. It only ensures that an explicitly authored sensor profile and its explicitly configured channel share the producer identity needed for trusted acquisition.
- Control continues to consume the resulting MeasurementChannel through its existing signal mapping. Physical sensor terminals remain in the Instrumentation wiring domain.

## Remaining work

- Add an engineer-facing explicit temperature MeasurementChannel/acquisition-profile authoring workflow, with source interface, producer identity, unit, timestamp domain, freshness, coefficients, calibration and adapter binding all explicit.
- Ensure the chosen project instrumentation source interface is commissioned against the intended Core RTD/Thermocouple identity; no inference from equipment names or display labels.
- Add a project-scoped read model joining Core sensor identity, acquisition profile, MeasurementChannel, producer health and Control consumers without merging their ownership.
- Project that joined source status in the Instrumentation workspace and expose only commissioned/valid MeasurementChannels as Control signal sources.
- Do not create MeasurementChannels merely on sensor creation; do not map physical Core terminal roles directly to Control FBD ports.

## Verification

- Source-only fetch-back verification. No tests, imports, compilation, lint, CI/workflows, startup/runtime, GUI, accessibility or numerical checks were run.
- Sensor acquisition and Control signal commissioning remain unaccepted pending the explicit authoring workflow and engineer journey.
