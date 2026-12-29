# A3.15 — Transactional Core temperature-sensor lifecycle
Date: 2026-12-29
Working base: PR #2022 continuation branch

## Source changes
- Added typed immutable Application commands for RTD and Thermocouple creation and supported mutable-property updates in `core/application/commands/temperature_sensor_commands.py`.
- Added `TemperatureSensorModelService`, which creates the existing Core RTD/Thermocouple models, registers them through canonical Network APIs, validates model parameters, and records transaction undo actions.
- Updates are limited to mutable name and in-service properties. RTD wiring configuration and Thermocouple type remain immutable because their terminal contracts are constructor-defined.
- Registered the four command types in canonical `ModelCommandHandlers` and delegated through existing `ModelService`.

## Fetch-back evidence
- Commands: `325c4b98a5d226cbd51f9fb9ee17efa86a3937bf`
- Service: `13f3070d8983985cd99db690aa7f51f2bba7ac35`
- Command handlers: `131dd65bae0bd3a1fcbe71aa3cf2246d8350159e`
- Model service facade: `f8d38a758e68cfb21507107dd4722075bbdbde63`

## Explicitly not implemented
- Semantic deletion: deferred until dependency closure across TemperatureInstrumentInventory, instrumentation wiring and MeasurementChannel/source references is implemented.
- UI CreationDefinition/equipment catalogue integration.
- Instrumentation workspace projection and Control terminal projection.
- Save/reopen round-trip, undo/redo execution and migration acceptance.

## Verification boundary
Source fetch-back only. No tests, imports, compilation, CI, startup, runtime, GUI, accessibility or numerical checks were run. Source integration is complete for create/update commands only; end-to-end lifecycle acceptance remains open.
